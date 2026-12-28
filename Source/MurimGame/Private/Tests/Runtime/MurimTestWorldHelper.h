#pragma once

#include "CoreMinimal.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/WorldSettings.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Scalability.h"
#include "Settings/MurimUserSettings.h"
#include "UnrealEngine.h"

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

/**
 * RAII guard saving and restoring Scalability quality levels, graphics/lighting CVars,
 * GSystemResolution, GAreScreenMessagesEnabled, and UMurimUserSettings state across tests.
 */
struct FMurimScopedSettingsAndCvarGuard
{
	struct FSavedFloatCvar
	{
		IConsoleVariable* Var = nullptr;
		float Value = 0.0f;
		EConsoleVariableFlags Priority = ECVF_SetByConstructor;
	};

	struct FSavedIntCvar
	{
		IConsoleVariable* Var = nullptr;
		int32 Value = 0;
		EConsoleVariableFlags Priority = ECVF_SetByConstructor;
	};

	Scalability::FQualityLevels SavedQualityLevels;
	TArray<FSavedFloatCvar> SavedFloatCvars;
	TArray<FSavedIntCvar> SavedIntCvars;
	FMurimDisplayGraphicsSettings SavedDisplayGraphics;
	FMurimCameraUserSettings SavedCamera;
	FMurimHeroUserSettings SavedHero;
	bool bHasSavedUserSettings = false;
	bool bSavedPlaytestIniIsolated = false;
	FString SavedPlaytestIniRelativePath;
	bool bSavedScreenMessages = true;
	uint32 SavedResX = 0;
	uint32 SavedResY = 0;
	EWindowMode::Type SavedWindowMode = EWindowMode::Windowed;

	FMurimScopedSettingsAndCvarGuard()
	    : SavedQualityLevels(Scalability::GetQualityLevels()), bSavedScreenMessages(GAreScreenMessagesEnabled),
	      SavedResX(GSystemResolution.ResX), SavedResY(GSystemResolution.ResY),
	      SavedWindowMode(GSystemResolution.WindowMode)
	{
#if !UE_BUILD_SHIPPING
		bSavedPlaytestIniIsolated = UMurimUserSettings::IsPlaytestIniIsolated();
		SavedPlaytestIniRelativePath = UMurimUserSettings::GetPlaytestIniRelativePath();
#endif
		if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			SavedDisplayGraphics = Settings->GetDisplayGraphicsSettings();
			SavedCamera = Settings->GetCameraUserSettings();
			SavedHero = Settings->GetHeroUserSettings();
			bHasSavedUserSettings = true;
		}

		IConsoleManager& CM = IConsoleManager::Get();
		static const TCHAR* const FloatCvarNames[] = {
		    TEXT("r.ScreenPercentage"),
		    TEXT("r.Tonemapper.Sharpen"),
		    TEXT("r.LightMaxDrawDistanceScale"),
		    TEXT("r.Shadow.Virtual.ResolutionLodBiasLocal"),
		    TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"),
		    TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectionalMoving"),
		};
		for (const TCHAR* Name : FloatCvarNames)
		{
			if (IConsoleVariable* Var = CM.FindConsoleVariable(Name))
			{
				SavedFloatCvars.Add(FSavedFloatCvar{
				    Var, Var->GetFloat(), static_cast<EConsoleVariableFlags>(Var->GetFlags() & ECVF_SetByMask)});
			}
		}

		static const TCHAR* const IntCvarNames[] = {
		    TEXT("r.Nanite.Streaming.StreamingPoolSize"),
		    TEXT("r.AntiAliasingMethod"),
		    TEXT("r.VSync"),
		    TEXT("r.Lumen.TranslucencyVolume.Enable"),
		    TEXT("r.Lumen.TranslucencyVolume.GridPixelSize"),
		    TEXT("r.Lumen.DiffuseIndirect.Allow"),
		    TEXT("r.Lumen.Reflections.Allow"),
		    TEXT("r.Shadow.Virtual.Enable"),
		    TEXT("r.Shadow.Virtual.MaxPhysicalPages"),
		    TEXT("r.Shadow.Virtual.Cache.ForceInvalidateLocal"),
		    TEXT("r.DistanceFieldAO"),
		    TEXT("r.AOQuality"),
		    TEXT("r.AmbientOcclusionLevels"),
		    TEXT("r.AOSpecularOcclusionMode"),
		};
		for (const TCHAR* Name : IntCvarNames)
		{
			if (IConsoleVariable* Var = CM.FindConsoleVariable(Name))
			{
				SavedIntCvars.Add(FSavedIntCvar{Var, Var->GetInt(),
				                                static_cast<EConsoleVariableFlags>(Var->GetFlags() & ECVF_SetByMask)});
			}
		}
	}

	~FMurimScopedSettingsAndCvarGuard()
	{
#if !UE_BUILD_SHIPPING
		if (!bSavedPlaytestIniIsolated)
		{
			if (UMurimUserSettings::IsPlaytestIniIsolated())
			{
				UMurimUserSettings::ClearPlaytestIniOverrideForTest();
			}
		}
		else if (!SavedPlaytestIniRelativePath.IsEmpty() &&
		         UMurimUserSettings::GetPlaytestIniRelativePath() != SavedPlaytestIniRelativePath)
		{
			FString ResolvedPriorIni;
			if (UMurimUserSettings::ValidatePlaytestIniRelativePath(SavedPlaytestIniRelativePath, ResolvedPriorIni))
			{
				UMurimUserSettings::SetPlaytestIniOverrideForTest(ResolvedPriorIni);
			}
		}
#endif
		if (bHasSavedUserSettings)
		{
			if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
			{
				const FMurimDisplayGraphicsSettings CurDG = Settings->GetDisplayGraphicsSettings();
				const FMurimCameraUserSettings CurCam = Settings->GetCameraUserSettings();
				const FMurimHeroUserSettings CurHero = Settings->GetHeroUserSettings();
				const bool bDgChanged = CurDG.WindowMode != SavedDisplayGraphics.WindowMode ||
				                        CurDG.Width != SavedDisplayGraphics.Width ||
				                        CurDG.Height != SavedDisplayGraphics.Height ||
				                        CurDG.bVSyncEnabled != SavedDisplayGraphics.bVSyncEnabled ||
				                        CurDG.GraphicsQualityPreset != SavedDisplayGraphics.GraphicsQualityPreset ||
				                        CurDG.UpscalerMode != SavedDisplayGraphics.UpscalerMode ||
				                        !FMath::IsNearlyEqual(CurDG.RenderScalePct, SavedDisplayGraphics.RenderScalePct,
				                                              1e-3f) ||
				                        !FMath::IsNearlyEqual(CurDG.UpscalerSharpness,
				                                              SavedDisplayGraphics.UpscalerSharpness, 1e-4f);
				const bool bCamChanged =
				    !FMath::IsNearlyEqual(CurCam.MouseLookSensitivity, SavedCamera.MouseLookSensitivity, 1e-4f) ||
				    CurCam.bInvertLookY != SavedCamera.bInvertLookY ||
				    !FMath::IsNearlyEqual(CurCam.BaseFlightSpeedCmPerSec, SavedCamera.BaseFlightSpeedCmPerSec, 1e-2f);
				const bool bHeroChanged =
				    !FMath::IsNearlyEqual(CurHero.FovDeg, SavedHero.FovDeg, 1e-3f) ||
				    !FMath::IsNearlyEqual(CurHero.DistanceScale, SavedHero.DistanceScale, 1e-4f) ||
				    CurHero.bRecenter != SavedHero.bRecenter || CurHero.bLeftShoulder != SavedHero.bLeftShoulder ||
				    CurHero.bMotionBlur != SavedHero.bMotionBlur || CurHero.bSprintToggle != SavedHero.bSprintToggle;

				if (bDgChanged || bCamChanged || bHeroChanged)
				{
					const FString TempIni = FPaths::Combine(
					    FPaths::ProjectSavedDir(), TEXT("Automation"),
					    FString::Printf(TEXT("SettingsGuard_%s.ini"), *FGuid::NewGuid().ToString()));
					if (bDgChanged)
					{
						Settings->ApplyDisplayAndGraphicsSettings(SavedDisplayGraphics, TempIni);
					}
					if (bCamChanged)
					{
						Settings->SetCameraUserSettings(SavedCamera, TempIni);
					}
					if (bHeroChanged)
					{
						Settings->SetHeroUserSettings(SavedHero, TempIni);
					}
					if (GConfig)
					{
						GConfig->UnloadFile(TempIni);
					}
					IFileManager::Get().Delete(*TempIni, false, true);
				}
			}
		}

		Scalability::SetQualityLevels(SavedQualityLevels);
		if (GEngine)
		{
			if (UGameUserSettings* EngineSettings = GEngine->GetGameUserSettings())
			{
				EngineSettings->ScalabilityQuality = SavedQualityLevels;
			}
		}

		auto RestorePriority = [](IConsoleVariable* Var, EConsoleVariableFlags Priority)
		{
			if (Priority < ECVF_SetByCode)
			{
				Var->Unset(ECVF_SetByCode);
			}
			if (Priority < ECVF_SetByGameSetting)
			{
				Var->Unset(ECVF_SetByGameSetting);
			}
			if (Priority < ECVF_SetByScalability)
			{
				Var->Unset(ECVF_SetByScalability);
			}
		};
		for (const FSavedFloatCvar& Entry : SavedFloatCvars)
		{
			if (Entry.Var)
			{
				RestorePriority(Entry.Var, Entry.Priority);
				Entry.Var->Set(Entry.Value, Entry.Priority);
			}
		}
		for (const FSavedIntCvar& Entry : SavedIntCvars)
		{
			if (Entry.Var)
			{
				RestorePriority(Entry.Var, Entry.Priority);
				Entry.Var->Set(Entry.Value, Entry.Priority);
			}
		}

		if (GSystemResolution.ResX != SavedResX || GSystemResolution.ResY != SavedResY ||
		    GSystemResolution.WindowMode != SavedWindowMode)
		{
			FSystemResolution::RequestResolutionChange(SavedResX, SavedResY, SavedWindowMode);
		}
		GAreScreenMessagesEnabled = bSavedScreenMessages;
	}

	FMurimScopedSettingsAndCvarGuard(const FMurimScopedSettingsAndCvarGuard&) = delete;
	FMurimScopedSettingsAndCvarGuard& operator=(const FMurimScopedSettingsAndCvarGuard&) = delete;
};
