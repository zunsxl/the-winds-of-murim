#pragma once

#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/World.h"

/**
 * RAII helper creating an isolated game UWorld for T-ENG-* automation tests.
 */
struct FMurimScopedTestWorld
{
	UWorld* World = nullptr;

	explicit FMurimScopedTestWorld(bool bBeginPlay = true)
	{
		World = UWorld::CreateWorld(EWorldType::Game, false);
		if (World && GEngine)
		{
			FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
			WorldContext.SetCurrentWorld(World);
			if (bBeginPlay)
			{
				World->InitializeActorsForPlay(FURL());
				World->BeginPlay();
			}
		}
	}

	~FMurimScopedTestWorld()
	{
		if (World)
		{
			World->EndPlay(EEndPlayReason::Quit);
			if (GEngine)
			{
				GEngine->DestroyWorldContext(World);
			}
			World->DestroyWorld(false);
			World = nullptr;
		}
	}
};
