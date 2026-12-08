#pragma once

#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/WorldSettings.h"

/**
 * RAII helper creating an isolated game UWorld for T-ENG-* automation tests.
 */
struct FMurimScopedTestWorld
{
	UWorld* World = nullptr;
	UGameInstance* GameInstance = nullptr;

	explicit FMurimScopedTestWorld(bool bBeginPlay = true, TSubclassOf<AGameModeBase> GameModeClass = nullptr)
	{
		if (GameModeClass && GEngine)
		{
			GameInstance = NewObject<UGameInstance>(GEngine);
			if (GameInstance)
			{
				GameInstance->AddToRoot();
				GameInstance->InitializeStandalone();
				World = GameInstance->GetWorld();
				if (World)
				{
					if (AWorldSettings* WS = World->GetWorldSettings())
					{
						WS->DefaultGameMode = GameModeClass;
					}
					World->SetGameMode(FURL());
				}
			}
		}
		else
		{
			World = UWorld::CreateWorld(EWorldType::Game, false);
			if (World && GEngine)
			{
				FWorldContext& WorldContext = GEngine->CreateNewWorldContext(EWorldType::Game);
				WorldContext.SetCurrentWorld(World);
			}
		}

		if (World && bBeginPlay)
		{
			World->InitializeActorsForPlay(FURL());
			World->BeginPlay();
		}
	}

	~FMurimScopedTestWorld()
	{
		if (World)
		{
			World->EndPlay(EEndPlayReason::Quit);
			if (GameInstance)
			{
				GameInstance->Shutdown();
			}
			if (GEngine)
			{
				GEngine->DestroyWorldContext(World);
			}
			World->DestroyWorld(false);
			World = nullptr;
		}
		if (GameInstance)
		{
			GameInstance->RemoveFromRoot();
			GameInstance = nullptr;
		}
	}
};
