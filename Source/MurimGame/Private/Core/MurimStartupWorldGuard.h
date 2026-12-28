#pragma once

#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "UObject/Package.h"

namespace MurimStartupWorldGuard
{
/**
 * Returns true when a Murim gameplay WorldSubsystem should be created for Outer.
 * Skips the throwaway /Temp/Untitled_0 world created by UGameEngine::Init() -> InitializeStandalone()
 * before GEngine->IsInitialized() becomes true and before LoadMap() opens the default map,
 * eliminating duplicate startup config/MPC loads and transient UFont GC cache flushes.
 */
inline bool ShouldCreateGameWorldSubsystem(const UObject* Outer)
{
	const UWorld* World = Cast<UWorld>(Outer);
	if (!World || !World->IsGameWorld())
	{
		return false;
	}
	if (!GIsEditor && !GIsAutomationTesting && GEngine && !GEngine->IsInitialized())
	{
		const UPackage* Outermost = World->GetOutermost();
		if (Outermost && Outermost->GetName().StartsWith(TEXT("/Temp/Untitled")))
		{
			return false;
		}
	}
	return true;
}
} // namespace MurimStartupWorldGuard
