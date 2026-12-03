#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"

/**
 * Custom collision trace channels mirrored in Config/DefaultEngine.ini.
 * No other source file may reference raw ECC_GameTraceChannelN constants.
 */
inline constexpr ECollisionChannel ECC_MurimGround = ECC_GameTraceChannel1;
inline constexpr ECollisionChannel ECC_MurimCameraFloor = ECC_GameTraceChannel2;
