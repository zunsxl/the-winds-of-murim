#pragma once

#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif

namespace MurimResidentRuntime
{
/** The shipped map in a game world of its own, as T-ENG-34 loads it. */
struct FCity
{
	UGameInstance* GameInstance = nullptr;
	UWorld* World = nullptr;
	UWorld* PreviousWorld = GWorld;
	bool bPreviousPlay = GIsPlayInEditorWorld;

	bool Load()
	{
		GameInstance = NewObject<UGameInstance>(GEngine);
		GameInstance->AddToRoot();
		GameInstance->InitializeStandalone(TEXT("T_ENG_61_Standalone"));
		FWorldContext* const Context = GameInstance->GetWorldContext();
		// Always give the map and its streamed detail a private play world. Earlier tests may have
		// unloaded the editor package, in which case a standalone load would keep the detail alive.
		Context->PIEInstance = 9;
#if WITH_EDITOR
		if (GIsEditor && !IsRunningGame())
		{
			Context->WorldType = EWorldType::PIE;
		}
#endif
		FString Error;
		const FURL Url(nullptr, MurimAssetPaths::CrossingsMap, TRAVEL_Absolute);
		World = GEngine->LoadMap(*Context, Url, nullptr, Error) ? Context->World() : nullptr;
		const bool bWhole = World && AMurimGameMode::EnsureDetailSublevelLoaded(World);
#if WITH_EDITOR
		FStaticMeshCompilingManager::Get().FinishAllCompilation();
#endif
		return bWhole;
	}

	~FCity()
	{
		if (World)
		{
			World->EndPlay(EEndPlayReason::Quit);
			GameInstance->Shutdown();
			World->RemoveFromRoot();
			World->DestroyWorld(false);
			GEngine->DestroyWorldContext(World);
		}
		if (GameInstance)
		{
			GameInstance->RemoveFromRoot();
		}
		GWorld = PreviousWorld ? PreviousWorld : GWorld;
		GIsPlayInEditorWorld = bPreviousPlay;
	}
};
} // namespace MurimResidentRuntime
