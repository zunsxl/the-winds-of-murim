#pragma once

#include "Engine/EngineTypes.h"
#include "UObject/NameTypes.h"

/**
 * Shared collision channels and profile constants for The Winds of Murim.
 * Must match Config/DefaultEngine.ini [/Script/Engine.CollisionProfile].
 * Never reference raw ECC_GameTraceChannelN literals outside this header (RC-2).
 */
constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;

namespace MurimCollisionProfiles
{
	inline constexpr const TCHAR* Terrain = TEXT("MurimTerrain");

	inline FName GetTerrainProfileName()
	{
		return FName(Terrain);
	}
}
