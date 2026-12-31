/*
 * PROJECT:     CompuVerse Recovery CD tools launcher
 * LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
 * PURPOSE:     Reads \TOOLS\TOOLS.INI from the disc and runs the tools it lists
 * COPYRIGHT:   Copyright 2026 Verse Corporation
 *
 * The disc carries the Hiren's BootCD PE and DLC Boot trees exactly as they
 * ship. TOOLS.INI is generated at build time from what is actually on the
 * disc, so this program never assumes a tool exists: it lists what the
 * manifest says and starts it.
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlwapi.h>

#include "resource.h"

static INT ShowCVMessage(HWND owner, LPCWSTR text, LPCWSTR caption);

#define IDC_SEARCH  1001
#define IDC_LIST    1002
#define IDC_RUN     1003
#define IDC_FOLDER  1004
#define IDC_RESCAN  1005
#define IDC_STATUS  1006

#define KIND_EXE 0
#define KIND_CMD 1

#define FIELD_COUNT 7

typedef struct _TOOL
{
    WCHAR Category[80];
    WCHAR Name[160];
    WCHAR Path[MAX_PATH];
    WCHAR Desc[200];
    INT   Bits;
    INT   Kind;
} TOOL;

static TOOL  *g_Tools;
static INT    g_Count;
static INT    g_Capacity;
static WCHAR  g_Root[8];
static WCHAR  g_ToolsDir[MAX_PATH];
static HWND   g_hList;
static HWND   g_hSearch;
static HWND   g_hStatus;
static HWND   g_hRun;
static HFONT  g_hFont;

static VOID CopyField(WCHAR *dst, SIZE_T cch, LPCWSTR src)
{
    if (!src)
    {
        dst[0] = 0;
        return;
    }
    lstrcpynW(dst, src, (int)cch);
    dst[cch - 1] = 0;
}

static BOOL AppendTool(const TOOL *tool)
{
    if (g_Count == g_Capacity)
    {
        INT newCapacity = g_Capacity ? g_Capacity * 2 : 512;
        TOOL *grown = (TOOL *)realloc(g_Tools, newCapacity * sizeof(TOOL));
        if (!grown)
            return FALSE;
        g_Tools = grown;
        g_Capacity = newCapacity;
    }
    g_Tools[g_Count++] = *tool;
    return TRUE;
}

/* Reads the whole manifest as UTF-8 and turns it into wide characters. */
static WCHAR *ReadFileAsWide(LPCWSTR path)
{
    HANDLE hFile;
    DWORD size, read;
    char *bytes;
    WCHAR *text;
    INT wlen;

    hFile = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (hFile == INVALID_HANDLE_VALUE)
        return NULL;

    size = GetFileSize(hFile, NULL);
    if (size == INVALID_FILE_SIZE || size == 0 || size > (64 * 1024 * 1024))
    {
        CloseHandle(hFile);
        return NULL;
    }

    bytes = (char *)malloc(size + 1);
    if (!bytes)
    {
        CloseHandle(hFile);
        return NULL;
    }
    if (!ReadFile(hFile, bytes, size, &read, NULL) || read != size)
    {
        free(bytes);
        CloseHandle(hFile);
        return NULL;
    }
    CloseHandle(hFile);
    bytes[size] = 0;

    wlen = MultiByteToWideChar(CP_UTF8, 0, bytes, size, NULL, 0);
    text = (WCHAR *)malloc((wlen + 1) * sizeof(WCHAR));
    if (text)
    {
        MultiByteToWideChar(CP_UTF8, 0, bytes, size, text, wlen);
        text[wlen] = 0;
    }
    free(bytes);
    return text;
}

/* One record per line: TOOL|Category|Name|RelativePath|Description|Bitness|Kind */
static BOOL LoadManifest(LPCWSTR path)
{
    WCHAR *text = ReadFileAsWide(path);
    WCHAR *line, *next;

    if (!text)
        return FALSE;

    line = text;
    while (*line)
    {
        WCHAR *fields[FIELD_COUNT];
        WCHAR *p;
        INT count = 0;

        next = wcschr(line, L'\n');
        if (next)
        {
            *next = 0;
            next++;
        }
        else
        {
            next = line + lstrlenW(line);
        }

        if (line[0] && line[lstrlenW(line) - 1] == L'\r')
            line[lstrlenW(line) - 1] = 0;

        if (line[0] && line[0] != L'#')
        {
            fields[count++] = line;
            p = line;
            while (*p && count < FIELD_COUNT)
            {
                if (*p == L'|')
                {
                    *p = 0;
                    fields[count++] = p + 1;
                }
                p++;
            }

            if (count == FIELD_COUNT && !lstrcmpiW(fields[0], L"TOOL"))
            {
                TOOL tool;

                ZeroMemory(&tool, sizeof(tool));
                CopyField(tool.Category, ARRAYSIZE(tool.Category), fields[1]);
                CopyField(tool.Name, ARRAYSIZE(tool.Name), fields[2]);
                CopyField(tool.Path, ARRAYSIZE(tool.Path), fields[3]);
                CopyField(tool.Desc, ARRAYSIZE(tool.Desc), fields[4]);
                tool.Bits = (INT)wcstol(fields[5], NULL, 10);
                tool.Kind = !lstrcmpiW(fields[6], L"cmd") ? KIND_CMD : KIND_EXE;

                if (tool.Path[0])
                    AppendTool(&tool);
            }
        }

        line = next;
    }

    free(text);
    return g_Count > 0;
}

/* The disc can be any letter, so look for \TOOLS\TOOLS.INI on every drive. */
static BOOL FindManifest(WCHAR *manifestPath, DWORD cch)
{
    WCHAR drives[512];
    WCHAR *drive;

    if (!GetLogicalDriveStringsW(ARRAYSIZE(drives) - 1, drives))
        return FALSE;

    for (drive = drives; *drive; drive += lstrlenW(drive) + 1)
    {
        WCHAR candidate[MAX_PATH];

        lstrcpynW(candidate, drive, ARRAYSIZE(candidate));
        lstrcatW(candidate, L"TOOLS\\TOOLS.INI");
        if (GetFileAttributesW(candidate) != INVALID_FILE_ATTRIBUTES)
        {
            lstrcpynW(g_Root, drive, ARRAYSIZE(g_Root));
            lstrcpynW(manifestPath, candidate, (int)cch);
            lstrcpynW(g_ToolsDir, drive, ARRAYSIZE(g_ToolsDir));
            lstrcatW(g_ToolsDir, L"TOOLS");
            return TRUE;
        }
    }

    return FALSE;
}

static VOID UpdateStatus(INT shown)
{
    WCHAR buffer[160];

    if (!g_Count)
        wsprintfW(buffer, L"No TOOLS.INI found on any drive of this disc.");
    else if (shown == g_Count)
        wsprintfW(buffer, L"%d tools on this disc.", g_Count);
    else
        wsprintfW(buffer, L"%d of %d tools.", shown, g_Count);

    SetWindowTextW(g_hStatus, buffer);
}

static BOOL MatchesFilter(const TOOL *tool, LPCWSTR filter)
{
    if (!filter || !filter[0])
        return TRUE;

    if (StrStrIW(tool->Name, filter))
        return TRUE;
    if (StrStrIW(tool->Category, filter))
        return TRUE;
    if (StrStrIW(tool->Desc, filter))
        return TRUE;

    return FALSE;
}

static VOID FillList(VOID)
{
    WCHAR filter[128];
    INT i, shown = 0;

    GetWindowTextW(g_hSearch, filter, ARRAYSIZE(filter));

    SendMessageW(g_hList, WM_SETREDRAW, FALSE, 0);
    ListView_DeleteAllItems(g_hList);

    for (i = 0; i < g_Count; i++)
    {
        LVITEMW item;
        WCHAR type[32];

        if (!MatchesFilter(&g_Tools[i], filter))
            continue;

        ZeroMemory(&item, sizeof(item));
        item.mask = LVIF_TEXT | LVIF_PARAM;
        item.iItem = shown;
        item.pszText = g_Tools[i].Category;
        item.lParam = i;

        if (ListView_InsertItem(g_hList, &item) < 0)
            continue;

        ListView_SetItemText(g_hList, shown, 1, g_Tools[i].Name);

        if (g_Tools[i].Kind == KIND_CMD)
            wsprintfW(type, L"cmd");
        else if (g_Tools[i].Bits == 64)
            wsprintfW(type, L"exe 64");
        else if (g_Tools[i].Bits == 32)
            wsprintfW(type, L"exe 32");
        else
            wsprintfW(type, L"exe");

        ListView_SetItemText(g_hList, shown, 2, type);
        ListView_SetItemText(g_hList, shown, 3, g_Tools[i].Desc);
        shown++;
    }

    SendMessageW(g_hList, WM_SETREDRAW, TRUE, 0);
    InvalidateRect(g_hList, NULL, TRUE);
    UpdateStatus(shown);

    if (shown > 0)
    {
        ListView_SetItemState(g_hList, 0, LVIS_SELECTED | LVIS_FOCUSED, LVIS_SELECTED | LVIS_FOCUSED);
    }

    EnableWindow(g_hRun, shown > 0);
}

static VOID RunTool(const TOOL *tool)
{
    WCHAR fullPath[MAX_PATH];
    WCHAR workDir[MAX_PATH];
    WCHAR commandLine[MAX_PATH + 32];
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    WCHAR *slash;

    lstrcpynW(fullPath, g_Root, ARRAYSIZE(fullPath));
    lstrcatW(fullPath, tool->Path);

    if (GetFileAttributesW(fullPath) == INVALID_FILE_ATTRIBUTES)
    {
        WCHAR message[MAX_PATH + 128];

        wsprintfW(message, L"%s is not on this disc.", tool->Name);
        ShowCVMessage(NULL, message, L"CompuVerse Tools");
        return;
    }

    lstrcpynW(workDir, fullPath, ARRAYSIZE(workDir));
    slash = wcsrchr(workDir, L'\\');
    if (slash)
        *slash = 0;

    ZeroMemory(&startup, sizeof(startup));
    startup.cb = sizeof(startup);
    ZeroMemory(&process, sizeof(process));

    if (tool->Kind == KIND_CMD)
    {
        /* DLC's launchers reach into Files\, Icon\ and Need\ relative to their own folder. */
        WCHAR fileName[MAX_PATH];

        lstrcpynW(fileName, tool->Path, ARRAYSIZE(fileName));
        slash = wcsrchr(fileName, L'\\');
        if (slash)
            lstrcpynW(fileName, slash + 1, ARRAYSIZE(fileName));

        wsprintfW(commandLine, L"cmd.exe /c \"%s\"", fileName);

        if (!CreateProcessW(NULL, commandLine, NULL, NULL, FALSE, 0, NULL, workDir, &startup, &process))
        {
            ShowCVMessage(NULL, L"Windows could not start this tool.", L"CompuVerse Tools");
            return;
        }
    }
    else
    {
        wsprintfW(commandLine, L"\"%s\"", fullPath);

        if (!CreateProcessW(NULL, commandLine, NULL, NULL, FALSE, 0, NULL, workDir, &startup, &process))
        {
            ShowCVMessage(NULL, L"Windows could not start this tool.", L"CompuVerse Tools");
            return;
        }
    }

    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
}

static VOID RunSelected(VOID)
{
    INT index = ListView_GetNextItem(g_hList, -1, LVNI_SELECTED);
    LVITEMW item;

    if (index < 0)
        return;

    ZeroMemory(&item, sizeof(item));
    item.mask = LVIF_PARAM;
    item.iItem = index;
    if (!ListView_GetItem(g_hList, &item))
        return;

    if (item.lParam >= 0 && item.lParam < g_Count)
        RunTool(&g_Tools[item.lParam]);
}

static VOID LayoutControls(HWND hWnd)
{
    RECT rc;
    INT width, height;
    INT margin = 8;
    INT statusHeight = 22;
    INT searchHeight = 24;

    GetClientRect(hWnd, &rc);
    width = rc.right - rc.left;
    height = rc.bottom - rc.top;

    MoveWindow(g_hSearch, margin + 52, margin, width - (2 * margin) - 52, searchHeight, TRUE);

    MoveWindow(g_hList, margin, margin + searchHeight + 6,
               width - (2 * margin), height - (2 * margin) - searchHeight - 6 - statusHeight - 34, TRUE);

    MoveWindow(g_hStatus, margin, height - statusHeight - 30, width - (2 * margin) - 300, statusHeight, TRUE);
    MoveWindow(g_hRun, width - margin - 280, height - statusHeight - 30, 88, 26, TRUE);
    MoveWindow(GetDlgItem(hWnd, IDC_FOLDER), width - margin - 186, height - statusHeight - 30, 178, 26, TRUE);
    MoveWindow(GetDlgItem(hWnd, IDC_RESCAN), width - margin - 88, height - statusHeight - 30, 80, 26, TRUE);
}

static VOID AddColumn(HWND list, INT index, LPCWSTR text, INT width)
{
    LVCOLUMNW column;

    ZeroMemory(&column, sizeof(column));
    column.mask = LVCF_TEXT | LVCF_WIDTH | LVCF_SUBITEM;
    column.pszText = (LPWSTR)text;
    column.cx = width;
    column.iSubItem = index;
    ListView_InsertColumn(list, index, &column);
}

static VOID CreateControls(HWND hWnd)
{
    HINSTANCE instance = GetModuleHandleW(NULL);
    WCHAR manifest[MAX_PATH];

    CreateWindowExW(0, L"STATIC", L"Search:", WS_CHILD | WS_VISIBLE | SS_LEFT,
                    8, 12, 44, 18, hWnd, NULL, instance, NULL);

    g_hSearch = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT", L"",
                                WS_CHILD | WS_VISIBLE | WS_TABSTOP | ES_AUTOHSCROLL,
                                60, 8, 200, 24, hWnd, (HMENU)IDC_SEARCH, instance, NULL);

    g_hList = CreateWindowExW(WS_EX_CLIENTEDGE, WC_LISTVIEWW, L"",
                              WS_CHILD | WS_VISIBLE | WS_TABSTOP | LVS_REPORT | LVS_SINGLESEL | LVS_SHOWSELALWAYS,
                              8, 40, 200, 200, hWnd, (HMENU)IDC_LIST, instance, NULL);
    ListView_SetExtendedListViewStyle(g_hList, LVS_EX_FULLROWSELECT | LVS_EX_DOUBLEBUFFER);

    AddColumn(g_hList, 0, L"Category", 190);
    AddColumn(g_hList, 1, L"Tool", 250);
    AddColumn(g_hList, 2, L"Type", 70);
    AddColumn(g_hList, 3, L"Notes", 380);

    g_hStatus = CreateWindowExW(0, L"STATIC", L"", WS_CHILD | WS_VISIBLE | SS_LEFT,
                                8, 240, 300, 20, hWnd, (HMENU)IDC_STATUS, instance, NULL);

    g_hRun = CreateWindowExW(0, L"BUTTON", L"Run", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
                             300, 240, 88, 26, hWnd, (HMENU)IDC_RUN, instance, NULL);
    CreateWindowExW(0, L"BUTTON", L"Open tools folder", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
                    400, 240, 178, 26, hWnd, (HMENU)IDC_FOLDER, instance, NULL);
    CreateWindowExW(0, L"BUTTON", L"Rescan", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
                    590, 240, 80, 26, hWnd, (HMENU)IDC_RESCAN, instance, NULL);

    if (g_hFont)
    {
        SendMessageW(g_hSearch, WM_SETFONT, (WPARAM)g_hFont, TRUE);
        SendMessageW(g_hStatus, WM_SETFONT, (WPARAM)g_hFont, TRUE);
        SendMessageW(g_hList, WM_SETFONT, (WPARAM)g_hFont, TRUE);
        SendMessageW(g_hRun, WM_SETFONT, (WPARAM)g_hFont, TRUE);
        SendMessageW(GetDlgItem(hWnd, IDC_FOLDER), WM_SETFONT, (WPARAM)g_hFont, TRUE);
        SendMessageW(GetDlgItem(hWnd, IDC_RESCAN), WM_SETFONT, (WPARAM)g_hFont, TRUE);
    }

    if (FindManifest(manifest, ARRAYSIZE(manifest)))
    {
        LoadManifest(manifest);
    }
    else
    {
        /* An empty window tells the user nothing. Say it out loud once, when the window is
           first built, and leave the status line for the rescans that follow. */
        ShowCVMessage(hWnd,
                    L"The tools are not on this disc.\r\n\r\n"
                    L"This launcher looks for TOOLS\\TOOLS.INI on every drive. Insert the "
                    L"CompuVerse Recovery disc, or plug the tools stick in, then press Rescan.",
                    L"CompuVerse Tools");
    }

    FillList();
}

static VOID Rescan(VOID)
{
    WCHAR manifest[MAX_PATH];

    g_Count = 0;
    g_Root[0] = 0;
    g_ToolsDir[0] = 0;

    if (FindManifest(manifest, ARRAYSIZE(manifest)))
        LoadManifest(manifest);

    FillList();
}

static LRESULT CALLBACK WndProc(HWND hWnd, UINT message, WPARAM wParam, LPARAM lParam)
{
    switch (message)
    {
        case WM_CREATE:
            CreateControls(hWnd);
            return 0;

        case WM_SIZE:
            LayoutControls(hWnd);
            return 0;

        case WM_SETFOCUS:
            SetFocus(g_hSearch);
            return 0;

        case WM_COMMAND:
            switch (LOWORD(wParam))
            {
                case IDC_SEARCH:
                    if (HIWORD(wParam) == EN_CHANGE)
                        FillList();
                    return 0;

                case IDC_RUN:
                    RunSelected();
                    return 0;

                case IDC_FOLDER:
                    if (g_ToolsDir[0])
                        ShellExecuteW(hWnd, L"open", g_ToolsDir, NULL, NULL, SW_SHOWNORMAL);
                    return 0;

                case IDC_RESCAN:
                    Rescan();
                    return 0;
            }
            break;

        case WM_NOTIFY:
        {
            NMHDR *header = (NMHDR *)lParam;

            if (header->idFrom == IDC_LIST)
            {
                if (header->code == NM_DBLCLK)
                {
                    RunSelected();
                    return 0;
                }
                if (header->code == LVN_KEYDOWN)
                {
                    NMLVKEYDOWN *key = (NMLVKEYDOWN *)lParam;

                    if (key->wVKey == VK_RETURN)
                    {
                        RunSelected();
                        return 0;
                    }
                }
            }
            break;
        }

        case WM_DESTROY:
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, message, wParam, lParam);
}

/* MessageBoxW puts a stock warning triangle on our dialogs. Show the launcher's own
   icon instead, so every box this program opens carries the product mark. */
static INT ShowCVMessage(HWND owner, LPCWSTR text, LPCWSTR caption)
{
    MSGBOXPARAMSW params;

    ZeroMemory(&params, sizeof(params));
    params.cbSize = sizeof(params);
    params.hwndOwner = owner;
    params.hInstance = GetModuleHandleW(NULL);
    params.lpszText = text;
    params.lpszCaption = caption;
    params.dwStyle = MB_OK | MB_USERICON;
    params.lpszIcon = MAKEINTRESOURCEW(IDI_CVTOOLS);

    return MessageBoxIndirectW(&params);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, LPWSTR commandLine, int showCommand)
{
    WNDCLASSEXW wc;
    HWND hWnd;
    MSG msg;
    INITCOMMONCONTROLSEX controls;
    NONCLIENTMETRICSW metrics;

    controls.dwSize = sizeof(controls);
    controls.dwICC = ICC_LISTVIEW_CLASSES;
    InitCommonControlsEx(&controls);

    metrics.cbSize = sizeof(metrics);
    if (SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof(metrics), &metrics, 0))
        g_hFont = CreateFontIndirectW(&metrics.lfMessageFont);

    ZeroMemory(&wc, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = instance;
    wc.hIcon = LoadIconW(instance, MAKEINTRESOURCEW(IDI_CVTOOLS));
    wc.hIconSm = wc.hIcon;
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);
    wc.lpszClassName = L"CompuVerseToolsWindow";

    if (!RegisterClassExW(&wc))
        return 1;

    hWnd = CreateWindowExW(0, wc.lpszClassName, L"CompuVerse Tools",
                           WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                           CW_USEDEFAULT, CW_USEDEFAULT, 900, 600,
                           NULL, NULL, instance, NULL);
    if (!hWnd)
        return 1;

    ShowWindow(hWnd, showCommand);
    UpdateWindow(hWnd);

    while (GetMessageW(&msg, NULL, 0, 0) > 0)
    {
        if (!IsDialogMessageW(hWnd, &msg))
        {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }

    if (g_hFont)
        DeleteObject(g_hFont);
    free(g_Tools);

    return (int)msg.wParam;
}
