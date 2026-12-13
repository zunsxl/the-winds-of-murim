#pragma once

#include "Engine/EngineTypes.h"
#include "UObject/NameTypes.h"

/**
 * Shared collision channels and profile constants for The Winds of Murim.
 * Must match Config/DefaultEngine.ini [/Script/Engine.CollisionProfile].
 * Never reference raw ECC_GameTraceChannelN literals outside this header (RC-2).
 */
constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;
constexpr ECollisionChannel ECC_MurimInteractable = ECC_GameTraceChannel2;
constexpr ECollisionChannel ECC_MurimGhostCamera = ECC_GameTraceChannel3;
constexpr ECollisionChannel ECC_MurimDoorLeaf = ECC_GameTraceChannel4;
constexpr ECollisionChannel ECC_MurimInteriorShelter = ECC_GameTraceChannel5;

namespace MurimCollisionProfiles
{
	inline constexpr const TCHAR* Terrain = TEXT("MurimTerrain");
	inline constexpr const TCHAR* GhostCamera = TEXT("MurimGhostCamera");
	inline constexpr const TCHAR* DoorLeaf = TEXT("MurimDoorLeaf");
	inline constexpr const TCHAR* InteriorShelter = TEXT("MurimInteriorShelter");

	inline FName GetTerrainProfileName()
	{
		return FName(Terrain);
	}

	inline FName GetGhostCameraProfileName()
	{
		return FName(GhostCamera);
	}

	inline FName GetDoorLeafProfileName()
	{
		return FName(DoorLeaf);
	}

	inline FName GetInteriorShelterProfileName()
	{
		return FName(InteriorShelter);
	}
}
