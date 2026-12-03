#pragma once

#include "CoreMinimal.h"

/**
 * Minimal pointer-blocking interface implemented by HUD panels (§3.5.7)
 * so AMurimPlayerController suppresses edge panning when the pointer is over a panel
 * without coupling Player/ to UI/.
 */
class MURIMGAME_API IMurimPointerBlocker
{
public:
    virtual ~IMurimPointerBlocker() = default;
    virtual bool IsPointerOverPanel() const = 0;
};
