#pragma once

#include "CoreMinimal.h"

/**
 * Single centralized owner for the temporary boot GC pause that skips empty-world TrimMemory() during initial
 * packaged LoadMap. Acquisition refuses to take ownership of a pre-existing unrelated GC pause, and release is
 * idempotent so repeated cleanup or shutdown can never resume an unrelated pause.
 */
namespace MurimBootGc
{
MURIMGAME_API bool AcquirePause();
MURIMGAME_API bool ReleasePause();
MURIMGAME_API bool IsPauseOwned();
} // namespace MurimBootGc
