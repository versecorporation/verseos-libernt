/*
 * PROJECT:     CompuVerse Shell
 * LICENSE:     GPL-2.0-or-later (https://spdx.org/licenses/GPL-2.0-or-later)
 * PURPOSE:     Media session windows shared by applications and the shell media controls
 * COPYRIGHT:   Copyright 2026 Ahmed ARIF <arif.ing@outlook.com>
 */

#pragma once

#define MEDIA_SESSION_CLASS L"CompuVerseMediaSession"
#define MEDIA_SESSION_STATUS L"CompuVerseMediaStatus"
#define MEDIA_SESSION_TICK L"CompuVerseMediaTick"
#define MEDIA_SESSION_TYPE L"CompuVerseMediaType"
#define MEDIA_SESSION_CONTROLS L"CompuVerseMediaControls"
#define MEDIA_SESSION_START L"CompuVerseMediaStart"
#define MEDIA_SESSION_LENGTH L"CompuVerseMediaLength"
#define MEDIA_SESSION_MIN_SEEK L"CompuVerseMediaMinSeek"
#define MEDIA_SESSION_MAX_SEEK L"CompuVerseMediaMaxSeek"
#define MEDIA_SESSION_POSITION L"CompuVerseMediaPosition"
#define MEDIA_SESSION_POSITION_TICK L"CompuVerseMediaPositionTick"
#define MEDIA_SESSION_SHUFFLE L"CompuVerseMediaShuffle"
#define MEDIA_SESSION_REPEAT L"CompuVerseMediaRepeat"
#define MEDIA_SESSION_RATE L"CompuVerseMediaRate"

#define MEDIA_SESSION_REQUEST_MESSAGE L"CompuVerseMediaRequest"

typedef enum _MEDIA_SESSION_REQUEST
{
    MEDIA_SESSION_REQUEST_POSITION,
    MEDIA_SESSION_REQUEST_SHUFFLE,
    MEDIA_SESSION_REQUEST_REPEAT,
    MEDIA_SESSION_REQUEST_RATE
} MEDIA_SESSION_REQUEST;

#define MEDIA_SESSION_CONTROL_BUTTON(Button) (1UL << (Button))
#define MEDIA_SESSION_CONTROL_REQUEST(Kind) (0x10000UL << (Kind))

#define MEDIA_SESSION_CONTROL_PLAY MEDIA_SESSION_CONTROL_BUTTON(0)
#define MEDIA_SESSION_CONTROL_PAUSE MEDIA_SESSION_CONTROL_BUTTON(1)
#define MEDIA_SESSION_CONTROL_STOP MEDIA_SESSION_CONTROL_BUTTON(2)
#define MEDIA_SESSION_CONTROL_NEXT MEDIA_SESSION_CONTROL_BUTTON(6)
#define MEDIA_SESSION_CONTROL_PREVIOUS MEDIA_SESSION_CONTROL_BUTTON(7)
