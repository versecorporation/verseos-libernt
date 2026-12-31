/*
 * PROJECT:     CompuVerse Launcher
 * LICENSE:     GPL-2.0-or-later
 * PURPOSE:     The tool grid on the CompuVerse Recovery CD
 *
 * Everything on screen comes from the disc's own manifest: the tiles are the tools
 * that are really there, their icons are read from their own executables, and the
 * counts are the list. Nothing is drawn that is not a tool.
 */

#include <windows.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlwapi.h>
#include <windowsx.h>
#include <stdio.h>
#include <stdlib.h>

#define IDI_LAUNCHER   101

#define MAX_TOOLS      2048
#define MAX_CATEGORIES 64
#define RAIL_W         196
#define HEADER_H       64
#define STATUS_H       30
#define TILE_W         104
#define TILE_H         118
#define ICON_PX        80
#define TILE_GAP       8

#define COLOR_BG        RGB(0x14, 0x16, 0x1a)
#define COLOR_RAIL      RGB(0x1b, 0x1e, 0x24)
#define COLOR_HEADER    RGB(0x1b, 0x1e, 0x24)
#define COLOR_TEXT      RGB(0xe8, 0xea, 0xee)
#define COLOR_DIM       RGB(0x8a, 0x91, 0x9c)
#define COLOR_HOVER     RGB(0x25, 0x2a, 0x33)
#define COLOR_SELECT    RGB(0x1f, 0x3a, 0x5c)
#define COLOR_ACCENT    RGB(0x02, 0x80, 0xfc)
#define COLOR_STATUS    RGB(0x1b, 0x1e, 0x24)

typedef struct _TOOL
{
    WCHAR Category[80];
    WCHAR Name[128];
    WCHAR Path[MAX_PATH];
    WCHAR Notes[192];
    WCHAR Kind[8];
    WCHAR IconPath[MAX_PATH];
    int   Bitness;
    HICON Icon;
    BOOL  IconTried;
} TOOL;

static TOOL  g_Tools[MAX_TOOLS];
static int   g_ToolCount;
static WCHAR g_Categories[MAX_CATEGORIES][80];
static int   g_CategoryCount;
static int   g_Filter[MAX_TOOLS];
static int   g_FilterCount;
static int   g_RailSel;              /* 0 = All */
static WCHAR g_Search[128];
static int   g_Scroll;
static int   g_Hover = -1;
static int   g_Sel = -1;
static BOOL  g_ListMode;
static DWORD g_StartTick;
static BOOL  g_Animating;
static HFONT g_FontUI, g_FontTitle, g_FontSmall;
static HWND  g_hSearch, g_hList;
static HBRUSH g_BgBrush, g_RailBrush, g_HeaderBrush;
static WCHAR g_IniPath[MAX_PATH];

/* ---------- manifest ---------- */

static void Trim(WCHAR *s)
{
    WCHAR *p = s;
    size_t n;
    while (*p == L' ' || *p == L'\t') p++;
    if (p != s) memmove(s, p, (wcslen(p) + 1) * sizeof(WCHAR));
    n = wcslen(s);
    while (n && (s[n - 1] == L' ' || s[n - 1] == L'\t' || s[n - 1] == L'\r' || s[n - 1] == L'\n'))
        s[--n] = 0;
}

static void CopyField(WCHAR *dst, size_t cch, const WCHAR *src, size_t len)
{
    if (len >= cch) len = cch - 1;
    memcpy(dst, src, len * sizeof(WCHAR));
    dst[len] = 0;
    Trim(dst);
}

static BOOL ParseLine(WCHAR *line, TOOL *tool)
{
    WCHAR *fields[8];
    int n = 0;
    WCHAR *p = line;

    ZeroMemory(tool, sizeof(*tool));
    fields[n++] = p;
    while (*p && n < 8)
    {
        if (*p == L'|')
        {
            *p = 0;
            fields[n++] = p + 1;
        }
        p++;
    }
    if (n < 4 || wcsncmp(fields[0], L"TOOL", 4) != 0)
        return FALSE;

    CopyField(tool->Category, ARRAYSIZE(tool->Category), fields[1], wcslen(fields[1]));
    CopyField(tool->Name, ARRAYSIZE(tool->Name), fields[2], wcslen(fields[2]));
    CopyField(tool->Path, ARRAYSIZE(tool->Path), fields[3], wcslen(fields[3]));
    if (n > 4) CopyField(tool->Notes, ARRAYSIZE(tool->Notes), fields[4], wcslen(fields[4]));
    if (n > 5) tool->Bitness = _wtoi(fields[5]);
    if (n > 6) CopyField(tool->Kind, ARRAYSIZE(tool->Kind), fields[6], wcslen(fields[6]));
    if (n > 7) CopyField(tool->IconPath, ARRAYSIZE(tool->IconPath), fields[7], wcslen(fields[7]));
    if (!tool->Name[0] || !tool->Path[0])
        return FALSE;
    if (!tool->Category[0])
        wcscpy(tool->Category, L"Other");
    if (!tool->Kind[0])
        wcscpy(tool->Kind, L"exe");
    return TRUE;
}

static BOOL FindManifest(void)
{
    WCHAR root[8];
    WCHAR candidate[MAX_PATH];
    int letter;

    for (letter = L'A'; letter <= L'Z'; letter++)
    {
        wsprintfW(root, L"%c:", letter);
        if (GetDriveTypeW(root) <= DRIVE_NO_ROOT_DIR)
            continue;
        wsprintfW(candidate, L"%s\\TOOLS\\TOOLS.INI", root);
        if (GetFileAttributesW(candidate) != INVALID_FILE_ATTRIBUTES)
        {
            lstrcpynW(g_IniPath, candidate, ARRAYSIZE(g_IniPath));
            return TRUE;
        }
    }
    return FALSE;
}

static void AddCategory(const WCHAR *name)
{
    int i;
    for (i = 0; i < g_CategoryCount; i++)
        if (!_wcsicmp(g_Categories[i], name))
            return;
    if (g_CategoryCount >= MAX_CATEGORIES)
        return;
    lstrcpynW(g_Categories[g_CategoryCount], name, 80);
    g_CategoryCount++;
}

static void LoadManifest(void)
{
    HANDLE file;
    char *raw;
    DWORD size = 0, read = 0;
    WCHAR *text, *line, *next;

    g_ToolCount = 0;
    g_CategoryCount = 0;
    if (!FindManifest())
        return;

    file = CreateFileW(g_IniPath, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (file == INVALID_HANDLE_VALUE)
        return;
    size = GetFileSize(file, NULL);
    if (size == 0 || size == INVALID_FILE_SIZE || size > (32u << 20))
    {
        CloseHandle(file);
        return;
    }
    raw = (char *)HeapAlloc(GetProcessHeap(), 0, size + 1);
    if (!raw)
    {
        CloseHandle(file);
        return;
    }
    ReadFile(file, raw, size, &read, NULL);
    raw[read] = 0;
    CloseHandle(file);

    text = (WCHAR *)HeapAlloc(GetProcessHeap(), 0, (read + 2) * sizeof(WCHAR));
    if (!text)
    {
        HeapFree(GetProcessHeap(), 0, raw);
        return;
    }
    MultiByteToWideChar(CP_UTF8, 0, raw, (int)read, text, (int)read + 1);
    text[read] = 0;
    HeapFree(GetProcessHeap(), 0, raw);

    for (line = text; line && *line && g_ToolCount < MAX_TOOLS; line = next)
    {
        next = wcschr(line, L'\n');
        if (next) *next++ = 0;
        if (ParseLine(line, &g_Tools[g_ToolCount]))
        {
            AddCategory(g_Tools[g_ToolCount].Category);
            g_ToolCount++;
        }
    }
    HeapFree(GetProcessHeap(), 0, text);
}

/* ---------- filtering ---------- */

static BOOL Matches(const TOOL *tool, const WCHAR *needle)
{
    if (g_RailSel > 0 && _wcsicmp(tool->Category, g_Categories[g_RailSel - 1]))
        return FALSE;
    if (!needle || !*needle)
        return TRUE;
    if (StrStrIW(tool->Name, needle)) return TRUE;
    if (StrStrIW(tool->Category, needle)) return TRUE;
    if (StrStrIW(tool->Notes, needle)) return TRUE;
    return FALSE;
}

static void Refilter(void)
{
    int i;
    g_FilterCount = 0;
    for (i = 0; i < g_ToolCount; i++)
        if (Matches(&g_Tools[i], g_Search))
            g_Filter[g_FilterCount++] = i;
    if (g_Sel >= g_FilterCount) g_Sel = g_FilterCount ? g_FilterCount - 1 : -1;
    g_Scroll = 0;
    g_Animating = TRUE;
    g_StartTick = GetTickCount();
}

/* ---------- icons ---------- */

static void DrawCompuVerseC(HDC hdc, int x, int y, int size, COLORREF color)
{
    /* The mark when a tool has no icon of its own: a bold C, drawn, not loaded. */
    HPEN pen = CreatePen(PS_SOLID, size / 8, color);
    HGDIOBJ oldPen = SelectObject(hdc, pen);
    HGDIOBJ oldBrush = SelectObject(hdc, GetStockObject(NULL_BRUSH));
    int inset = size / 6;
    Arc(hdc, x + inset, y + inset, x + size - inset, y + size - inset,
        x + size - inset, y + inset / 2, x + size - inset, y + size - inset / 2);
    SelectObject(hdc, oldPen);
    SelectObject(hdc, oldBrush);
    DeleteObject(pen);
}

static HICON ToolIcon(TOOL *tool)
{
    SHFILEINFOW info;
    WCHAR full[MAX_PATH];
    const WCHAR *source = tool->IconPath[0] ? tool->IconPath : tool->Path;

    if (tool->IconTried)
        return tool->Icon;
    tool->IconTried = TRUE;

    if (source[0] == L'\\' || (source[1] == L':'))
        lstrcpynW(full, source, ARRAYSIZE(full));
    else
        wsprintfW(full, L"%c:\\%s", g_IniPath[0], source);

    if (GetFileAttributesW(full) == INVALID_FILE_ATTRIBUTES)
        return NULL;

    /* An .ico the disc carries for this tool: load it straight, at the size we draw. */
    if (tool->IconPath[0])
    {
        tool->Icon = (HICON)LoadImageW(NULL, full, IMAGE_ICON, ICON_PX, ICON_PX, LR_LOADFROMFILE);
        if (!tool->Icon)
            tool->Icon = (HICON)LoadImageW(NULL, full, IMAGE_ICON, 0, 0, LR_LOADFROMFILE);
        if (tool->Icon)
            return tool->Icon;
    }

    if (SHGetFileInfoW(full, 0, &info, sizeof(info), SHGFI_ICON | SHGFI_LARGEICON))
        tool->Icon = info.hIcon;
    return tool->Icon;
}

/* ---------- layout ---------- */

static RECT GridRect(void)
{
    RECT rc;
    GetClientRect(GetParent(g_hSearch), &rc);
    rc.left = RAIL_W;
    rc.top = HEADER_H;
    rc.right -= 12;
    rc.bottom -= STATUS_H;
    return rc;
}

static int Columns(void)
{
    RECT rc = GridRect();
    int cols = (rc.right - rc.left) / (TILE_W + TILE_GAP);
    return cols < 1 ? 1 : cols;
}

static int IndexFromPoint(int x, int y)
{
    RECT rc = GridRect();
    int cols = Columns(), col, row;
    if (x < rc.left || y < rc.top || x > rc.right || y > rc.bottom)
        return -1;
    col = (x - rc.left) / (TILE_W + TILE_GAP);
    row = (y - rc.top + g_Scroll) / (TILE_H + TILE_GAP);
    if (col >= cols) return -1;
    return row * cols + col;
}

static int RailHit(int y)
{
    int index = (y - HEADER_H - 12) / 34;
    if (y < HEADER_H + 12) return -1;
    if (index < 0 || index > g_CategoryCount) return -1;
    return index;
}

/* ---------- painting ---------- */

static void PaintGrid(HDC hdc)
{
    RECT client, rc = GridRect();
    int cols = Columns();
    int i;
    DWORD elapsed = GetTickCount() - g_StartTick;
    HGDIOBJ oldFont = SelectObject(hdc, g_FontUI);
    SetBkMode(hdc, TRANSPARENT);

    for (i = 0; i < g_FilterCount; i++)
    {
        TOOL *tool = &g_Tools[g_Filter[i]];
        int col = i % cols, row = i / cols;
        RECT tile;
        HBRUSH brush;
        HGDIOBJ oldBrush;
        WCHAR label[128];
        SIZE textSize;

        /* The stagger: each tile arrives a little after the one before it. */
        if (g_Animating && elapsed < (DWORD)(i * 14))
            continue;

        tile.left = rc.left + col * (TILE_W + TILE_GAP);
        tile.top = rc.top + row * (TILE_H + TILE_GAP) - g_Scroll;
        tile.right = tile.left + TILE_W;
        tile.bottom = tile.top + TILE_H;
        if (tile.bottom < rc.top || tile.top > rc.bottom)
            continue;

        brush = CreateSolidBrush(i == g_Sel ? COLOR_SELECT : (i == g_Hover ? COLOR_HOVER : COLOR_BG));
        oldBrush = SelectObject(hdc, brush);
        RoundRect(hdc, tile.left, tile.top, tile.right, tile.bottom, 8, 8);
        SelectObject(hdc, oldBrush);
        DeleteObject(brush);

        {
            HICON icon = ToolIcon(tool);
            int cx = tile.left + (TILE_W - ICON_PX) / 2;
            int cy = tile.top + 10;
            if (icon)
                DrawIconEx(hdc, cx, cy, icon, ICON_PX, ICON_PX, 0, NULL, DI_NORMAL);
            else
                DrawCompuVerseC(hdc, cx, cy, ICON_PX, COLOR_ACCENT);
        }

        lstrcpynW(label, tool->Name, ARRAYSIZE(label));
        GetTextExtentPoint32W(hdc, label, lstrlenW(label), &textSize);
        while (textSize.cx > TILE_W - 10 && lstrlenW(label) > 4)
        {
            label[lstrlenW(label) - 4] = 0;
            wcscat(label, L"...");
            GetTextExtentPoint32W(hdc, label, lstrlenW(label), &textSize);
        }
        SetTextColor(hdc, COLOR_TEXT);
        DrawTextW(hdc, label, -1, &(RECT){tile.left + 4, tile.top + ICON_PX + 14,
                                         tile.right - 4, tile.bottom - 2},
                  DT_CENTER | DT_WORDBREAK | DT_NOPREFIX | DT_END_ELLIPSIS);
    }

    SelectObject(hdc, oldFont);
    (void)client;
}

static void PaintChrome(HDC hdc, RECT *client)
{
    RECT rail = {0, 0, RAIL_W, client->bottom};
    RECT header = {RAIL_W, 0, client->right, HEADER_H};
    RECT status = {0, client->bottom - STATUS_H, client->right, client->bottom};
    HGDIOBJ oldFont;
    int i;
    WCHAR text[160];

    FillRect(hdc, &rail, g_RailBrush);
    FillRect(hdc, &header, g_HeaderBrush);
    FillRect(hdc, &status, g_RailBrush);
    SetBkMode(hdc, TRANSPARENT);

    oldFont = SelectObject(hdc, g_FontTitle);
    SetTextColor(hdc, COLOR_TEXT);
    TextOutW(hdc, 18, 18, L"CompuVerse", 10);
    SelectObject(hdc, oldFont);

    /* Rail: All first, then every category the manifest names, with its count. */
    oldFont = SelectObject(hdc, g_FontUI);
    for (i = 0; i <= g_CategoryCount; i++)
    {
        RECT item = {8, HEADER_H + 12 + i * 34, RAIL_W - 8, HEADER_H + 12 + i * 34 + 30};
        const WCHAR *name = (i == 0) ? L"All" : g_Categories[i - 1];
        int count = 0, j;

        for (j = 0; j < g_ToolCount; j++)
        {
            if (i == 0) count++;
            else if (!_wcsicmp(g_Tools[j].Category, g_Categories[i - 1])) count++;
        }
        if (i == g_RailSel)
        {
            HBRUSH b = CreateSolidBrush(COLOR_SELECT);
            HGDIOBJ ob = SelectObject(hdc, b);
            RoundRect(hdc, item.left, item.top, item.right, item.bottom, 6, 6);
            SelectObject(hdc, ob);
            DeleteObject(b);
        }
        SetTextColor(hdc, i == g_RailSel ? COLOR_TEXT : COLOR_DIM);
        DrawTextW(hdc, name, -1, &item, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        wsprintfW(text, L"%d", count);
        SetTextColor(hdc, COLOR_DIM);
        DrawTextW(hdc, text, -1, &item, DT_RIGHT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
    }
    SelectObject(hdc, oldFont);

    /* Status line: what is on screen, out of what is on the disc. */
    oldFont = SelectObject(hdc, g_FontSmall);
    SetTextColor(hdc, COLOR_DIM);
    wsprintfW(text, L"%d of %d tools%s", g_FilterCount, g_ToolCount,
              g_ToolCount == 0 ? L" - no TOOLS.INI found on any drive" : L" on this disc");
    {
        RECT line = {RAIL_W + 12, client->bottom - STATUS_H, client->right - 12, client->bottom};
        DrawTextW(hdc, text, -1, &line, DT_LEFT | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
    }
    SelectObject(hdc, oldFont);
}

static void OnPaint(HWND hWnd)
{
    PAINTSTRUCT ps;
    HDC hdc = BeginPaint(hWnd, &ps);
    RECT client;
    HDC mem;
    HBITMAP bmp;
    HGDIOBJ old;
    GetClientRect(hWnd, &client);

    mem = CreateCompatibleDC(hdc);
    bmp = CreateCompatibleBitmap(hdc, client.right, client.bottom);
    old = SelectObject(mem, bmp);

    FillRect(mem, &client, g_BgBrush);
    PaintGrid(mem);
    PaintChrome(mem, &client);

    BitBlt(hdc, 0, 0, client.right, client.bottom, mem, 0, 0, SRCCOPY);
    SelectObject(mem, old);
    DeleteObject(bmp);
    DeleteDC(mem);
    EndPaint(hWnd, &ps);
}

/* ---------- list view ---------- */

static void FillList(void)
{
    int i;
    LVITEMW item;
    if (!g_hList) return;
    SendMessageW(g_hList, LVM_DELETEALLITEMS, 0, 0);
    for (i = 0; i < g_FilterCount; i++)
    {
        TOOL *tool = &g_Tools[g_Filter[i]];
        ZeroMemory(&item, sizeof(item));
        item.mask = LVIF_TEXT;
        item.iItem = i;
        item.pszText = tool->Name;
        SendMessageW(g_hList, LVM_INSERTITEMW, 0, (LPARAM)&item);
        SendMessageW(g_hList, LVM_SETITEMTEXTW, i, (LPARAM)&(LVITEMW){LVIF_TEXT, i, 1, 0, 0, tool->Category});
        SendMessageW(g_hList, LVM_SETITEMTEXTW, i, (LPARAM)&(LVITEMW){LVIF_TEXT, i, 2, 0, 0, tool->Kind});
        SendMessageW(g_hList, LVM_SETITEMTEXTW, i, (LPARAM)&(LVITEMW){LVIF_TEXT, i, 3, 0, 0, tool->Notes});
    }
}

static void SetListMode(HWND hWnd, BOOL list)
{
    g_ListMode = list;
    ShowWindow(g_hSearch, list ? SW_HIDE : SW_SHOW);
    ShowWindow(g_hList, list ? SW_SHOW : SW_HIDE);
    if (list) FillList();
    InvalidateRect(hWnd, NULL, TRUE);
}

/* ---------- actions ---------- */

static void RunTool(HWND hWnd, int filteredIndex)
{
    TOOL *tool;
    WCHAR full[MAX_PATH];
    HINSTANCE result;

    if (filteredIndex < 0 || filteredIndex >= g_FilterCount)
        return;
    tool = &g_Tools[g_Filter[filteredIndex]];
    if (tool->Path[0] == L'\\' || tool->Path[1] == L':')
        lstrcpynW(full, tool->Path, ARRAYSIZE(full));
    else
        wsprintfW(full, L"%c:\\%s", g_IniPath[0], tool->Path);

    if (!_wcsicmp(tool->Kind, L"cmd"))
    {
        WCHAR cmd[MAX_PATH + 32];
        wsprintfW(cmd, L"cmd.exe /c \"%s\"", full);
        result = ShellExecuteW(hWnd, L"open", L"cmd.exe", cmd, NULL, SW_SHOWNORMAL);
    }
    else
    {
        result = ShellExecuteW(hWnd, L"open", full, NULL, NULL, SW_SHOWNORMAL);
    }

    if ((INT_PTR)result <= 32)
        MessageBoxW(hWnd, L"This tool could not be started from this disc.",
                    L"CompuVerse Launcher", MB_ICONWARNING | MB_OK);
}

/* ---------- window ---------- */

static LRESULT CALLBACK WndProc(HWND hWnd, UINT message, WPARAM wParam, LPARAM lParam)
{
    switch (message)
    {
    case WM_CREATE:
        g_hSearch = CreateWindowExW(0, L"EDIT", L"",
                                    WS_CHILD | WS_VISIBLE | ES_AUTOHSCROLL,
                                    RAIL_W + 12, 16, 420, 30, hWnd, (HMENU)100,
                                    GetModuleHandleW(NULL), NULL);
        SendMessageW(g_hSearch, WM_SETFONT, (WPARAM)g_FontUI, TRUE);
        SendMessageW(g_hSearch, EM_SETCUEBANNER, TRUE, (LPARAM)L"Search tools");
        g_hList = CreateWindowExW(WS_EX_CLIENTEDGE, WC_LISTVIEWW, L"",
                                  WS_CHILD | LVS_REPORT | LVS_SINGLESEL | LVS_SHOWSELALWAYS,
                                  RAIL_W, HEADER_H, 100, 100, hWnd, (HMENU)101,
                                  GetModuleHandleW(NULL), NULL);
        SendMessageW(g_hList, WM_SETFONT, (WPARAM)g_FontUI, TRUE);
        {
            LVCOLUMNW column = {LVCF_TEXT | LVCF_WIDTH};
            column.pszText = L"Tool";     column.cx = 240; SendMessageW(g_hList, LVM_INSERTCOLUMNW, 0, (LPARAM)&column);
            column.pszText = L"Category"; column.cx = 160; SendMessageW(g_hList, LVM_INSERTCOLUMNW, 1, (LPARAM)&column);
            column.pszText = L"Type";     column.cx = 70;  SendMessageW(g_hList, LVM_INSERTCOLUMNW, 2, (LPARAM)&column);
            column.pszText = L"Notes";    column.cx = 380; SendMessageW(g_hList, LVM_INSERTCOLUMNW, 3, (LPARAM)&column);
        }
        SetTimer(hWnd, 1, 16, NULL);
        return 0;

    case WM_SIZE:
        if (g_hList)
        {
            RECT rc;
            GetClientRect(hWnd, &rc);
            MoveWindow(g_hList, RAIL_W, HEADER_H, rc.right - RAIL_W - 12,
                       rc.bottom - HEADER_H - STATUS_H, TRUE);
            MoveWindow(g_hSearch, RAIL_W + 12, 16, (rc.right - RAIL_W) / 2, 30, TRUE);
        }
        InvalidateRect(hWnd, NULL, TRUE);
        return 0;

    case WM_TIMER:
        if (g_Animating)
        {
            if (GetTickCount() - g_StartTick > (DWORD)(g_FilterCount * 14 + 250))
                g_Animating = FALSE;
            InvalidateRect(hWnd, NULL, FALSE);
        }
        return 0;

    case WM_ERASEBKGND:
        return 1;

    case WM_PAINT:
        OnPaint(hWnd);
        return 0;

    case WM_COMMAND:
        if (LOWORD(wParam) == 100 && HIWORD(wParam) == EN_CHANGE)
        {
            GetWindowTextW(g_hSearch, g_Search, ARRAYSIZE(g_Search));
            Refilter();
            if (g_ListMode) FillList();
            InvalidateRect(hWnd, NULL, TRUE);
        }
        return 0;

    case WM_MOUSEMOVE:
        if (!g_ListMode)
        {
            int hit = IndexFromPoint(GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam));
            int rail = RailHit(GET_Y_LPARAM(lParam));
            if (GET_X_LPARAM(lParam) < RAIL_W && rail >= 0)
            {
                if (rail != g_RailSel)
                {
                    g_RailSel = rail;
                    Refilter();
                    InvalidateRect(hWnd, NULL, TRUE);
                }
            }
            else if (hit != g_Hover)
            {
                g_Hover = hit;
                InvalidateRect(hWnd, NULL, FALSE);
            }
        }
        return 0;

    case WM_LBUTTONDOWN:
        if (!g_ListMode)
        {
            int hit = IndexFromPoint(GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam));
            if (hit >= 0 && hit < g_FilterCount)
            {
                g_Sel = hit;
                InvalidateRect(hWnd, NULL, FALSE);
            }
        }
        return 0;

    case WM_LBUTTONDBLCLK:
        if (!g_ListMode)
        {
            int hit = IndexFromPoint(GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam));
            if (hit >= 0) RunTool(hWnd, hit);
        }
        return 0;

    case WM_KEYDOWN:
        if (wParam == VK_TAB)
        {
            SetListMode(hWnd, !g_ListMode);
            return 0;
        }
        if (!g_ListMode)
        {
            int cols = Columns();
            if (wParam == VK_RIGHT) g_Sel = min(g_Sel + 1, g_FilterCount - 1);
            else if (wParam == VK_LEFT) g_Sel = max(g_Sel - 1, 0);
            else if (wParam == VK_DOWN) g_Sel = min(g_Sel + cols, g_FilterCount - 1);
            else if (wParam == VK_UP) g_Sel = max(g_Sel - cols, 0);
            else if (wParam == VK_RETURN) { RunTool(hWnd, g_Sel); return 0; }
            else if (wParam == VK_ESCAPE) { DestroyWindow(hWnd); return 0; }
            else return DefWindowProcW(hWnd, message, wParam, lParam);
            InvalidateRect(hWnd, NULL, FALSE);
            return 0;
        }
        return 0;

    case WM_MOUSEWHEEL:
        g_Scroll -= GET_WHEEL_DELTA_WPARAM(wParam) / WHEEL_DELTA * (TILE_H / 2);
        if (g_Scroll < 0) g_Scroll = 0;
        InvalidateRect(hWnd, NULL, FALSE);
        return 0;

    case WM_NOTIFY:
        if (((NMHDR *)lParam)->idFrom == 101 && ((NMHDR *)lParam)->code == NM_DBLCLK)
        {
            int index = (int)SendMessageW(g_hList, LVM_GETNEXTITEM, -1, LVNI_SELECTED);
            if (index >= 0) RunTool(hWnd, index);
        }
        return 0;

    case WM_CTLCOLOREDIT:
        SetTextColor((HDC)wParam, COLOR_TEXT);
        SetBkColor((HDC)wParam, COLOR_RAIL);
        return (LRESULT)g_RailBrush;

    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hWnd, message, wParam, lParam);
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, LPWSTR commandLine, int show)
{
    WNDCLASSEXW cls = {sizeof(cls)};
    HWND hWnd;
    MSG msg;
    INITCOMMONCONTROLSEX controls = {sizeof(controls), ICC_LISTVIEW_CLASSES | ICC_STANDARD_CLASSES};
    NONCLIENTMETRICSW metrics = {sizeof(metrics)};

    (void)previous;
    (void)commandLine;

    InitCommonControlsEx(&controls);
    CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);

    SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof(metrics), &metrics, 0);
    g_FontUI = CreateFontIndirectW(&metrics.lfMessageFont);
    g_FontSmall = CreateFontW(-12, 0, 0, 0, FW_NORMAL, 0, 0, 0, DEFAULT_CHARSET,
                              OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                              DEFAULT_PITCH, L"Segoe UI");
    g_FontTitle = CreateFontW(-20, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET,
                              OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, CLEARTYPE_QUALITY,
                              DEFAULT_PITCH, L"Segoe UI");

    g_BgBrush = CreateSolidBrush(COLOR_BG);
    g_RailBrush = CreateSolidBrush(COLOR_RAIL);
    g_HeaderBrush = CreateSolidBrush(COLOR_HEADER);

    LoadManifest();
    Refilter();

    cls.lpfnWndProc = WndProc;
    cls.hInstance = instance;
    cls.hCursor = LoadCursorW(NULL, IDC_ARROW);
    cls.hbrBackground = g_BgBrush;
    cls.lpszClassName = L"CompuVerseLauncher";
    /* The icon is in the resources, so the window, the taskbar and the shortcut all
       take the CompuVerse mark at whatever size each of them asks for. */
    cls.hIcon = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(IDI_LAUNCHER), IMAGE_ICON,
                                  GetSystemMetrics(SM_CXICON), GetSystemMetrics(SM_CYICON),
                                  LR_DEFAULTCOLOR);
    cls.hIconSm = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(IDI_LAUNCHER), IMAGE_ICON,
                                    GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON),
                                    LR_DEFAULTCOLOR);
    if (!cls.hIcon) cls.hIcon = LoadIconW(NULL, IDI_APPLICATION);
    if (!cls.hIconSm) cls.hIconSm = cls.hIcon;
    RegisterClassExW(&cls);

    hWnd = CreateWindowExW(0, cls.lpszClassName, L"CompuVerse Launcher " LAUNCHER_VERSION,
                           WS_OVERLAPPEDWINDOW | WS_MAXIMIZE, CW_USEDEFAULT, CW_USEDEFAULT, 1000, 700,
                           NULL, NULL, instance, NULL);
    if (!hWnd)
        return 1;

    ShowWindow(hWnd, SW_SHOWMAXIMIZED);
    UpdateWindow(hWnd);

    while (GetMessageW(&msg, NULL, 0, 0) > 0)
    {
        if (!IsDialogMessageW(hWnd, &msg))
        {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    return (int)msg.wParam;
}
