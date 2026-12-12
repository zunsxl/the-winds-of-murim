/*
 * Upstream Art-Pipeline Traceability (consumed by T-ENG-12 and T-ENG-15):
 * Staged and imported .uasset/.umap deliverables loaded by T-ENG-12 / T-ENG-15 are validated
 * upstream via `tools/art/lint_art.py --require-imported` across test-plan checks:
 *   LINT-ART-01, LINT-ART-02, LINT-ART-03, LINT-ART-04,
 *   LINT-ART-05, LINT-ART-06, LINT-ART-07, LINT-ART-08,
 *   LINT-ART-09, LINT-ART-10.
 */

#include "Camera/MurimCameraRig.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/Button.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SplineComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/AutomationTest.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraTypes.h"
#include "PCGComponent.h"
#include "PCGGraph.h"
#include "PCGVolume.h"
#include "Scalability.h"
#include "Settings/MurimUserSettings.h"
#include "StaticMeshResources.h"
#include "Subsystems/PCGSubsystem.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "UI/MurimUISubsystem.h"
#include "UObject/Package.h"
#include "UObject/UnrealType.h"
#include "VT/RuntimeVirtualTexture.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "MaterialShared.h"
#include "Materials/Material.h"
#include "Materials/MaterialExpressionTextureSample.h"
#include "Materials/MaterialExpressionTime.h"
#include "Materials/MaterialFunction.h"
#include "Modules/ModuleManager.h"
#include "RHI.h"
#endif

namespace
{
	constexpr EAutomationTestFlags GMurimIntegrationTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;

	/**
	 * Loads /Game/Maps/L_HomeValley into an isolated EWorldType::Game world
	 * and tears it down deterministically when destroyed.
	 */
	struct FMurimScopedHomeValleyWorld
	{
		UGameInstance* GameInstance = nullptr;
		UWorld* World = nullptr;
		UWorld* PreviousGWorld = nullptr;
		bool bPreviousPlayInEditorWorld = false;
		FString LoadError;

		bool LoadHomeValley()
		{
			if (!GEngine)
			{
				LoadError = TEXT("GEngine unavailable");
				return false;
			}
			PreviousGWorld = GWorld;
			bPreviousPlayInEditorWorld = GIsPlayInEditorWorld;
			GameInstance = NewObject<UGameInstance>(GEngine);
			if (!GameInstance)
			{
				LoadError = TEXT("Failed to allocate UGameInstance");
				return false;
			}
			GameInstance->AddToRoot();
			GameInstance->InitializeStandalone(TEXT("T_ENG_12_Standalone"));

			FWorldContext* Context = GameInstance->GetWorldContext();
			if (!Context)
			{
				LoadError = TEXT("Missing WorldContext");
				return false;
			}

			// If EditorStartupMap already initialized L_HomeValley in the Editor process,
			// duplicate it as a PIE world so WorldPartition's always-loaded OFPA actors
			// (ALandscape, LandscapeStreamingProxy, water, HISMC) are cloned cleanly.
			if (FindPackage(nullptr, MurimAssetPaths::HomeValleyMap) != nullptr)
			{
				Context->PIEInstance = 9;
#if WITH_EDITOR
				if (GIsEditor && !IsRunningGame())
				{
					Context->WorldType = EWorldType::PIE;
				}
#endif
			}

			// Ensure AMurimPlayerController exists prior to BeginPlay in headless -nullrhi runs.
			const FDelegateHandle InitActorsHandle = FWorldDelegates::OnWorldInitializedActors.AddLambda(
				[Context](const UWorld::FActorsInitializedParams& Params)
				{
					if (Params.World && Params.World == Context->World() && !Params.World->GetFirstPlayerController())
					{
						FActorSpawnParameters SpawnParams;
						SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
						Params.World->SpawnActor<AMurimPlayerController>(
							AMurimPlayerController::StaticClass(),
							FVector::ZeroVector,
							FRotator::ZeroRotator,
							SpawnParams);
					}
				});

			const FURL MapUrl(nullptr, MurimAssetPaths::HomeValleyMap, TRAVEL_Absolute);
			const bool bLoaded = GEngine->LoadMap(*Context, MapUrl, nullptr, LoadError);
			FWorldDelegates::OnWorldInitializedActors.Remove(InitActorsHandle);
			if (!bLoaded)
			{
				GWorld = PreviousGWorld;
				return false;
			}
			World = Context->World();
			return World != nullptr;
		}

		~FMurimScopedHomeValleyWorld()
		{
			if (World)
			{
				World->EndPlay(EEndPlayReason::Quit);
				if (GameInstance)
				{
					GameInstance->Shutdown();
				}
				World->RemoveFromRoot();
				World->DestroyWorld(false);
				if (GEngine)
				{
					GEngine->DestroyWorldContext(World);
				}
				World = nullptr;
			}
			if (GameInstance)
			{
				GameInstance->RemoveFromRoot();
				GameInstance = nullptr;
			}
			if (PreviousGWorld)
			{
				GWorld = PreviousGWorld;
				PreviousGWorld = nullptr;
			}
			GIsPlayInEditorWorld = bPreviousPlayInEditorWorld;
		}
	};

	struct FMurimIntegrationRefs
	{
		FMurimScopedHomeValleyWorld ScopedMap;
		UWorld* World = nullptr;
		AMurimGameMode* GM = nullptr;
		AMurimPlayerController* PC = nullptr;
		AMurimCameraRig* Rig = nullptr;
		UMurimTimeWeatherSubsystem* TW = nullptr;
		UMurimUISubsystem* UI = nullptr;

		bool Init(FAutomationTestBase& Test)
		{
			if (!ScopedMap.LoadHomeValley())
			{
				Test.AddError(FString::Printf(TEXT("T-ENG-12 LoadMap failed: %s"), *ScopedMap.LoadError));
				return false;
			}
			World = ScopedMap.World;
			GM = World->GetAuthGameMode<AMurimGameMode>();
			PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController());
			TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			UI = World->GetSubsystem<UMurimUISubsystem>();
			if (UI)
			{
				UI->EnsureUiInitialized();
			}
			Rig = GM ? GM->GetCameraRig() : nullptr;

			Test.TestNotNull(TEXT("T-ENG-12 L_HomeValley AMurimGameMode active"), GM);
			Test.TestNotNull(TEXT("T-ENG-12 AMurimPlayerController spawned"), PC);
			Test.TestNotNull(TEXT("T-ENG-12 AMurimCameraRig active"), Rig);
			Test.TestNotNull(TEXT("T-ENG-12 UMurimTimeWeatherSubsystem active"), TW);
			Test.TestNotNull(TEXT("T-ENG-12 UMurimUISubsystem active"), UI);
			return GM && PC && Rig && TW && UI;
		}
	};

	void VerifyTitleScreenState(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs, const TCHAR* PhaseTag)
	{
		UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget();
		UMurimPauseMenuWidget* PauseMenu = Refs.UI->GetPauseMenuWidget();
		Test.TestNotNull(FString::Printf(TEXT("%s TitleScreenWidget exists"), PhaseTag), Title);
		Test.TestEqual(
			FString::Printf(TEXT("%s SessionState == TitleScreen"), PhaseTag),
			static_cast<uint8>(Refs.GM->GetSessionState()),
			static_cast<uint8>(EMurimGameSessionState::TitleScreen));
		if (Title)
		{
			Test.TestEqual(
				FString::Printf(TEXT("%s TitleScreen visible"), PhaseTag),
				static_cast<uint8>(Title->GetVisibility()),
				static_cast<uint8>(ESlateVisibility::Visible));
			Test.TestTrue(TEXT("T-ENG-12 Title Start button enabled"), Title->GetStartButton() && Title->GetStartButton()->GetIsEnabled());
			Test.TestTrue(TEXT("T-ENG-12 Title Settings button enabled"), Title->GetSettingsButton() && Title->GetSettingsButton()->GetIsEnabled());
			Test.TestTrue(TEXT("T-ENG-12 Title Quit button enabled"), Title->GetQuitButton() && Title->GetQuitButton()->GetIsEnabled());
		}
		if (PauseMenu)
		{
			Test.TestEqual(
				FString::Printf(TEXT("%s PauseMenu collapsed"), PhaseTag),
				static_cast<uint8>(PauseMenu->GetVisibility()),
				static_cast<uint8>(ESlateVisibility::Collapsed));
		}
		Test.TestFalse(FString::Printf(TEXT("%s HUD hidden on TitleScreen"), PhaseTag), Refs.UI->IsHudActuallyVisible());
		Test.TestTrue(FString::Printf(TEXT("%s Clock in TitleScreen mode"), PhaseTag), Refs.TW->IsTitleScreenMode());
		Test.TestTrue(FString::Printf(TEXT("%s Clock paused on TitleScreen"), PhaseTag), Refs.TW->IsPaused());
		Test.TestTrue(FString::Printf(TEXT("%s Camera in TitleOrbitMode"), PhaseTag), Refs.Rig->IsTitleOrbitMode());

		const FMurimCameraPose OrbitBefore = Refs.Rig->GetPose();
		Test.TestTrue(
			FString::Printf(TEXT("%s Title orbit pitch == -24.5 deg"), PhaseTag),
			FMath::IsNearlyEqual(OrbitBefore.EffectivePitchDeg, -24.5, 0.1));
		const uint64 TicksBefore = Refs.TW->GetClockModel().GetTotalTicks();
		for (int32 Step = 0; Step < 20; ++Step)
		{
			Refs.Rig->Tick(0.05f);
			Refs.TW->Tick(0.05f);
		}
		const FMurimCameraPose OrbitAfter = Refs.Rig->GetPose();
		const double DriftDist = FVector::Dist2D(
			FVector(OrbitBefore.FocusXCm, OrbitBefore.FocusYCm, 0.0),
			FVector(OrbitAfter.FocusXCm, OrbitAfter.FocusYCm, 0.0));
		Test.TestTrue(FString::Printf(TEXT("%s Title orbit drifts smoothly"), PhaseTag), DriftDist > 50.0);
		Test.TestEqual(FString::Printf(TEXT("%s Clock remains inactive during Title drift"), PhaseTag), Refs.TW->GetClockModel().GetTotalTicks(), TicksBefore);
	}

	void VerifyFreshSessionState(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs, const TCHAR* PhaseTag)
	{
		UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget();
		UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget();
		UMurimCompassWidget* Compass = Refs.UI->GetCompassWidget();
		Test.TestEqual(
			FString::Printf(TEXT("%s SessionState == LiveValley"), PhaseTag),
			static_cast<uint8>(Refs.GM->GetSessionState()),
			static_cast<uint8>(EMurimGameSessionState::LiveValley));
		if (Title)
		{
			Test.TestEqual(
				FString::Printf(TEXT("%s TitleScreen collapsed"), PhaseTag),
				static_cast<uint8>(Title->GetVisibility()),
				static_cast<uint8>(ESlateVisibility::Collapsed));
		}
		Test.TestTrue(FString::Printf(TEXT("%s HUD visible"), PhaseTag), Refs.UI->IsHudActuallyVisible());
		Test.TestTrue(
			FString::Printf(TEXT("%s Compass visible"), PhaseTag),
			Compass && Compass->GetVisibility() != ESlateVisibility::Collapsed);

		Test.TestEqual(FString::Printf(TEXT("%s Year == 1"), PhaseTag), Refs.TW->GetYear(), 1);
		Test.TestEqual(FString::Printf(TEXT("%s Season == Spring"), PhaseTag), static_cast<uint8>(Refs.TW->GetSeason()), static_cast<uint8>(EMurimSeason::Spring));
		Test.TestEqual(FString::Printf(TEXT("%s Day == 1"), PhaseTag), Refs.TW->GetDayOfSeason(), 1);
		Test.TestEqual(FString::Printf(TEXT("%s TickInDay == 750 (07:30)"), PhaseTag), Refs.TW->GetTickInDay(), 750);
		Test.TestEqual(FString::Printf(TEXT("%s DayPhase == Day"), PhaseTag), static_cast<uint8>(Refs.TW->GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Day));
		Test.TestEqual(FString::Printf(TEXT("%s Weather == Clear"), PhaseTag), static_cast<uint8>(Refs.TW->GetDisplayWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
		Test.TestEqual(FString::Printf(TEXT("%s Speed == Normal"), PhaseTag), static_cast<uint8>(Refs.TW->GetActiveSpeed()), static_cast<uint8>(EMurimClockSpeed::Normal));
		Test.TestFalse(FString::Printf(TEXT("%s Clock running"), PhaseTag), Refs.TW->IsPaused());

		if (Hud)
		{
			Test.TestEqual(FString::Printf(TEXT("%s HUD calendar text"), PhaseTag), Hud->GetCalendarText(), FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
			Test.TestEqual(FString::Printf(TEXT("%s HUD day phase text"), PhaseTag), Hud->GetDayPhaseText(), FString(TEXT("Day")));
			Test.TestEqual(FString::Printf(TEXT("%s HUD weather text"), PhaseTag), Hud->GetWeatherText(), FString(TEXT("Clear")));
			Test.TestEqual(FString::Printf(TEXT("%s HUD Normal Selected"), PhaseTag), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Normal)), static_cast<uint8>(EMurimControlState::Selected));
		}

		Test.TestFalse(FString::Printf(TEXT("%s Camera exited TitleOrbitMode"), PhaseTag), Refs.Rig->IsTitleOrbitMode());
		const FMurimCameraPose Pose = Refs.Rig->GetPose();
		Test.TestTrue(FString::Printf(TEXT("%s Home FocusX == -15000"), PhaseTag), FMath::IsNearlyEqual(Pose.FocusXCm, -15000.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Home FocusY == 0"), PhaseTag), FMath::IsNearlyEqual(Pose.FocusYCm, 0.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Home Yaw == 0"), PhaseTag), FMath::IsNearlyEqual(Pose.YawDeg, 0.0, 0.1));
		Test.TestTrue(FString::Printf(TEXT("%s Home ArmLength == 9500"), PhaseTag), FMath::IsNearlyEqual(Pose.ArmLengthCm, 9500.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Home PitchOffset == 0"), PhaseTag), FMath::IsNearlyEqual(Pose.PitchOffsetDeg, 0.0, 0.1));
	}

	void AdvanceTwoDaysAndMoveCamera(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
	{
		Refs.TW->SetSpeed(EMurimClockSpeed::Fastest);
		for (int32 Step = 0; Step < 400; ++Step)
		{
			Refs.TW->Tick(0.05f);
		}
		Test.TestEqual(TEXT("T-ENG-12 Advanced 2 days -> Day 3"), Refs.TW->GetDayOfSeason(), 3);
		if (UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget())
		{
			Test.TestEqual(TEXT("T-ENG-12 HUD reflects Day 3"), Hud->GetCalendarText(), FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 3")));
		}

		const FMurimCameraPose BeforeMove = Refs.Rig->GetPose();
		Refs.PC->InjectSyntheticKeyAxis(1, 1, 1, 0, true);
		for (int32 Step = 0; Step < 20; ++Step)
		{
			Refs.PC->PlayerTick(0.05f);
		}
		Refs.PC->ClearHeldInputs();

		const FMurimCameraPose AfterMove = Refs.Rig->GetPose();
		const double MovedDist = FVector::Dist2D(
			FVector(BeforeMove.FocusXCm, BeforeMove.FocusYCm, 0.0),
			FVector(AfterMove.FocusXCm, AfterMove.FocusYCm, 0.0));
		Test.TestTrue(TEXT("T-ENG-12 Camera moved away from Home"), MovedDist > 500.0);
		Test.TestTrue(TEXT("T-ENG-12 Camera yaw rotated away from North"), AfterMove.YawDeg > 10.0);
	}

	void VerifyDualQuitTriggers(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
	{
		int32 QuitBroadcastCount = 0;
		const FDelegateHandle QuitHandle = Refs.GM->OnQuitRequested().AddLambda([&QuitBroadcastCount]()
		{
			++QuitBroadcastCount;
		});

		// Esc menu -> Quit
		Refs.GM->HandleEscapePressed();
		Test.TestEqual(TEXT("T-ENG-12 Esc opens PauseMenu"), static_cast<uint8>(Refs.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::PauseMenu));
		UMurimPauseMenuWidget* PauseMenu = Refs.UI->GetPauseMenuWidget();
		Test.TestNotNull(TEXT("T-ENG-12 PauseMenuWidget valid"), PauseMenu);
		if (PauseMenu)
		{
			PauseMenu->ClickQuit();
		}
		Test.TestTrue(TEXT("T-ENG-12 PauseMenu Quit requested shutdown"), Refs.GM->WasQuitRequested());
		Test.TestEqual(TEXT("T-ENG-12 PauseMenu Quit broadcast count == 1"), QuitBroadcastCount, 1);

		// Return to Title resets Quit flag, then Title -> Quit
		if (PauseMenu)
		{
			PauseMenu->ClickReturnToTitle();
		}
		Test.TestFalse(TEXT("T-ENG-12 ReturnToTitle clears bQuitRequested"), Refs.GM->WasQuitRequested());
		Refs.UI->GetTitleScreenWidget()->ClickQuit();
		Test.TestTrue(TEXT("T-ENG-12 TitleScreen Quit requested shutdown"), Refs.GM->WasQuitRequested());
		Test.TestEqual(TEXT("T-ENG-12 TitleScreen Quit broadcast count == 2"), QuitBroadcastCount, 2);

		Refs.GM->OnQuitRequested().Remove(QuitHandle);
	}

	void VerifyPreservedUiAssetsT15(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
	{
		UMurimUIStyleHelper* Helper = Refs.UI->GetStyleHelper();
		Test.TestNotNull(TEXT("T-ENG-15 StyleHelper valid"), Helper);
		if (!Helper)
		{
			return;
		}
		Test.TestTrue(TEXT("T-ENG-15 UIThemeConfig.json loaded from disk"), Helper->DidLoadFromDisk());
		const FMurimUIThemeConfig& Theme = Helper->GetTheme();
		Test.TestEqual(TEXT("T-ENG-15 UIThemeConfig schemaVersion == 1"), Theme.SchemaVersion, 1);

		const FString* TexturePaths[] = {
			&Theme.TitleWordmarkPath, &Theme.TitlePanelPath, &Theme.PrimaryButtonFramePath,
			&Theme.HudBarFramePath, &Theme.SunMoonDialBgPath, &Theme.SunMoonDialNeedlePath, &Theme.MenuIconPath,
			&Theme.SeasonSpringIconPath, &Theme.SeasonSummerIconPath, &Theme.SeasonAutumnIconPath, &Theme.SeasonWinterIconPath,
			&Theme.WeatherClearIconPath, &Theme.WeatherMistIconPath, &Theme.WeatherRainIconPath, &Theme.WeatherSnowIconPath,
			&Theme.ClockPauseIconPath, &Theme.ClockNormalIconPath, &Theme.ClockFastIconPath, &Theme.ClockFastestIconPath,
			&Theme.CompassBasePath, &Theme.CompassNeedlePath, &Theme.ModalFramePath, &Theme.DividerLinePath,
			&Theme.KeycapBadgePath, &Theme.CursorDefaultPath, &Theme.CursorCameraDragPath,
			&Theme.StateIdlePath, &Theme.StateHoverPath, &Theme.StatePressedPath, &Theme.StateSelectedPath, &Theme.StateDisabledPath,
			&Theme.CheckboxOffPath, &Theme.CheckboxOnPath, &Theme.DropdownArrowPath, &Theme.SliderTrackPath, &Theme.SliderThumbPath
		};
		for (const FString* TexPath : TexturePaths)
		{
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 UI texture resolved: %s"), **TexPath), Helper->ResolveTexture(**TexPath));
		}

		const FSlateFontInfo DisplayFont = Helper->BuildDisplayFontInfo(16);
		const FSlateFontInfo BodyFont = Helper->BuildBodyFontInfo(16);
		Test.TestNotNull(TEXT("T-ENG-15 ART-015 MurimDisplay font resolved"), DisplayFont.FontObject.Get());
		Test.TestNotNull(TEXT("T-ENG-15 ART-015 MurimBody font resolved"), BodyFont.FontObject.Get());

		Test.TestNotNull(TEXT("T-ENG-15 TitleScreenWidget valid"), Refs.UI->GetTitleScreenWidget());
		Test.TestNotNull(TEXT("T-ENG-15 HudBarWidget valid"), Refs.UI->GetHudBarWidget());
		Test.TestNotNull(TEXT("T-ENG-15 CompassWidget valid"), Refs.UI->GetCompassWidget());
		Test.TestNotNull(TEXT("T-ENG-15 PauseMenuWidget valid"), Refs.UI->GetPauseMenuWidget());
		Test.TestNotNull(TEXT("T-ENG-15 SettingsModalWidget valid"), Refs.UI->GetSettingsModalWidget());
		Test.TestNotNull(TEXT("T-ENG-15 CursorWidget valid"), Refs.UI->GetCursorWidget());
		if (UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget())
		{
			Test.TestFalse(TEXT("T-ENG-15 No duplicate Season label widget"), Hud->HasDuplicateSeasonLabelWidget());
		}
		if (UMurimSettingsModalWidget* Settings = Refs.UI->GetSettingsModalWidget())
		{
			Test.TestTrue(TEXT("T-ENG-15 Controls Reference rows populated"), Settings->GetControlsReferenceRowCount() > 0);
		}
	}

#if !UE_BUILD_SHIPPING
	void VerifyPauseToggleOnVfxCompsT15(
		FAutomationTestBase& Test,
		UMurimTimeWeatherSubsystem* TW,
		UNiagaraComponent* const (&BoundComps)[8],
		bool bPause)
	{
		const FNiagaraVariable SimSpeedVar(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SimulationSpeed);
		TW->SetPaused(bPause);
		TW->Tick(0.05f);
		const float PausedWindTime = TW->GetMpcParameterSnapshot().WindTime;
		Test.TestEqual(
			bPause ? TEXT("T-ENG-15 MPC.SimulationPaused == 1.0 on pause") : TEXT("T-ENG-15 MPC.SimulationPaused == 0.0 after unpause"),
			TW->GetMpcParameterSnapshot().SimulationPaused,
			bPause ? 1.0f : 0.0f);

		for (int32 Idx = 0; Idx < 8; ++Idx)
		{
			UNiagaraComponent* Comp = BoundComps[Idx];
			if (!Comp)
			{
				continue;
			}
			const float SimSpeed = Comp->GetOverrideParameters().GetParameterValueOrDefault<float>(SimSpeedVar, -1.0f);
			if (bPause)
			{
				Test.TestEqual(FString::Printf(TEXT("T-ENG-15 Comp[%d] User.SimulationSpeed == 0 on pause"), Idx), SimSpeed, 0.0f);
				Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] IsPaused == true on pause"), Idx), Comp->IsPaused());
				Test.TestEqual(FString::Printf(TEXT("T-ENG-15 Comp[%d] CustomTimeDilation == 0 on pause"), Idx), Comp->GetCustomTimeDilation(), 0.0f);
			}
			else
			{
				Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] User.SimulationSpeed > 0 after unpause"), Idx), SimSpeed > 0.0f);
				Test.TestFalse(FString::Printf(TEXT("T-ENG-15 Comp[%d] unpaused after unpause"), Idx), Comp->IsPaused());
				Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] CustomTimeDilation > 0 after unpause"), Idx), Comp->GetCustomTimeDilation() > 0.0f);
			}
		}

		for (int32 Step = 0; Step < 20; ++Step)
		{
			TW->Tick(0.05f);
		}
		if (bPause)
		{
			Test.TestEqual(TEXT("T-ENG-15 MPC.WindTime frozen across paused ticks"), TW->GetMpcParameterSnapshot().WindTime, PausedWindTime);
		}
		else
		{
			Test.TestTrue(TEXT("T-ENG-15 MPC.WindTime resumes after unpause"), TW->GetMpcParameterSnapshot().WindTime > PausedWindTime);
		}
	}

	void VerifyEightVfxBindingsAndPauseFreezeT15(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
	{
		const FName VfxTags[8] = {
			MurimSceneTags::ValleyMistVfx,
			MurimSceneTags::RainVfx,
			MurimSceneTags::SnowVfx,
			MurimSceneTags::AutumnLeavesVfx,
			MurimSceneTags::BlossomPetalsVfx,
			MurimSceneTags::SunlitMotesVfx,
			MurimSceneTags::FirefliesVfx,
			MurimSceneTags::WindGustVfx
		};

		UNiagaraComponent* BoundComps[8] = {};
		for (int32 Idx = 0; Idx < 8; ++Idx)
		{
			BoundComps[Idx] = Refs.TW->GetBoundVfxComponent(VfxTags[Idx]);
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 Bound Niagara actor [%s]"), *VfxTags[Idx].ToString()), BoundComps[Idx]);
			if (BoundComps[Idx])
			{
				Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 Niagara asset non-null [%s]"), *VfxTags[Idx].ToString()), BoundComps[Idx]->GetAsset());
			}
		}
		Test.TestNotNull(TEXT("T-ENG-15 MurimCanopyShafts actor resolved"), Refs.TW->GetBoundCanopyShaftsActor());

		Refs.TW->ForceClockState(1, EMurimSeason::Spring, 2, 1200);
		Refs.TW->ForceWeather(EMurimWeatherState::Clear, true);
		Refs.TW->SetPaused(false);
		for (int32 Step = 0; Step < 20; ++Step)
		{
			Refs.TW->Tick(0.05f);
		}
		Test.TestTrue(TEXT("T-ENG-15 Active MPC.WindTime advances"), Refs.TW->GetMpcParameterSnapshot().WindTime > 0.0f);
		if (AActor* CanopyActor = Refs.TW->GetBoundCanopyShaftsActor())
		{
			Test.TestFalse(TEXT("T-ENG-15 MurimCanopyShafts visible in Spring Clear Day"), CanopyActor->IsHidden());
		}

		VerifyPauseToggleOnVfxCompsT15(Test, Refs.TW, BoundComps, true);
		VerifyPauseToggleOnVfxCompsT15(Test, Refs.TW, BoundComps, false);
	}
#endif

	void VerifySkyLightAndPostProcessT17(FAutomationTestBase& Test, UWorld* World)
	{
		int32 SkyLightCount = 0;
		bool bRealTimeCapture = false;
		for (TActorIterator<ASkyLight> It(World); It; ++It)
		{
			if (const USkyLightComponent* SkyComp = It->GetLightComponent())
			{
				++SkyLightCount;
				bRealTimeCapture = bRealTimeCapture || SkyComp->bRealTimeCapture;
			}
		}
		Test.TestTrue(TEXT("T-ENG-17 L_HomeValley contains ASkyLight"), SkyLightCount >= 1);
		Test.TestTrue(TEXT("T-ENG-17 SkyLight bRealTimeCapture == true"), bRealTimeCapture);

		int32 PpvCount = 0;
		bool bZeroColorGradingLut = false;
		bool bAmbientOcclusionOk = false;
		for (TActorIterator<APostProcessVolume> It(World); It; ++It)
		{
			const APostProcessVolume* Ppv = *It;
			if (!Ppv)
			{
				continue;
			}
			++PpvCount;
			if (Ppv->Settings.bOverride_ColorGradingIntensity
			    && FMath::IsNearlyEqual(Ppv->Settings.ColorGradingIntensity, 0.0f, 1e-4f))
			{
				bZeroColorGradingLut = true;
			}
			if (Ppv->Settings.bOverride_AmbientOcclusionIntensity
			    && Ppv->Settings.AmbientOcclusionIntensity >= 0.44f - 1e-4f)
			{
				bAmbientOcclusionOk = true;
			}
		}
		Test.TestTrue(TEXT("T-ENG-17 L_HomeValley contains APostProcessVolume"), PpvCount >= 1);
		Test.TestTrue(TEXT("T-ENG-17 PostProcessVolume ColorGradingIntensity == 0.0f (HDR ACES)"), bZeroColorGradingLut);
		Test.TestTrue(TEXT("T-ENG-17 PostProcessVolume AmbientOcclusionIntensity >= 0.44f"), bAmbientOcclusionOk);
	}

	void VerifyRvtTileCountT17(FAutomationTestBase& Test, const TCHAR* AssetPath, int32 ExpectedTileCountLog2)
	{
		URuntimeVirtualTexture* Rvt = LoadObject<URuntimeVirtualTexture>(nullptr, AssetPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-17 Loaded RVT %s"), AssetPath), Rvt);
		if (!Rvt)
		{
			return;
		}
		const FIntProperty* TileProp = FindFProperty<FIntProperty>(URuntimeVirtualTexture::StaticClass(), TEXT("TileCount"));
		const int32 RawTileCount = TileProp ? TileProp->GetPropertyValue_InContainer(Rvt) : -1;
		Test.TestEqual(FString::Printf(TEXT("T-ENG-17 %s TileCount == %d"), AssetPath, ExpectedTileCountLog2), RawTileCount, ExpectedTileCountLog2);
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-17 %s GetTileCount() == %d"), AssetPath, 1 << ExpectedTileCountLog2),
			Rvt->GetTileCount(),
			1 << ExpectedTileCountLog2);
	}

	void VerifyNaniteMeshesT17(FAutomationTestBase& Test)
	{
		static const TCHAR* const NaniteMeshPaths[] = {
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01.SM_Rock_Cliff_01"),
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02.SM_Rock_Cliff_02"),
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01.SM_Rock_Boulder_01"),
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02.SM_Rock_Boulder_02"),
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01.SM_Rock_Scree_01"),
			TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_02.SM_Rock_Scree_02"),
			TEXT("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01.SM_Debris_FallenLog_01"),
			TEXT("/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01.SM_Debris_GroundStone_01"),
			TEXT("/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01.SM_Debris_CobbleScatter_01")
		};
		for (const TCHAR* MeshPath : NaniteMeshPaths)
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath);
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-17 Loaded mesh %s"), MeshPath), Mesh);
			if (Mesh)
			{
#if WITH_EDITORONLY_DATA
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-17 NaniteSettings.bEnabled == true on %s"), MeshPath),
					Mesh->GetNaniteSettings().bEnabled);
#else
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-17 HasValidNaniteData() == true on %s"), MeshPath),
					Mesh->HasValidNaniteData());
#endif
			}
		}
	}

#if WITH_EDITOR
	bool HasUnpausableTimeExpressionT17(const TConstArrayView<TObjectPtr<UMaterialExpression>>& Expressions)
	{
		for (const TObjectPtr<UMaterialExpression>& Expr : Expressions)
		{
			if (Expr && Expr->IsA<UMaterialExpressionTime>())
			{
				return true;
			}
		}
		return false;
	}

	void VerifyNoUnpausableMaterialTimeT17(FAutomationTestBase& Test)
	{
		IAssetRegistry& AssetRegistry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
		AssetRegistry.ScanPathsSynchronous({TEXT("/Game/Core"), TEXT("/Game/VFX")}, true);

		FARFilter Filter;
		Filter.PackagePaths.Add(FName(TEXT("/Game/Core")));
		Filter.PackagePaths.Add(FName(TEXT("/Game/VFX")));
		Filter.bRecursivePaths = true;
		Filter.ClassPaths.Add(UMaterial::StaticClass()->GetClassPathName());
		Filter.ClassPaths.Add(UMaterialFunction::StaticClass()->GetClassPathName());

		TArray<FAssetData> Assets;
		AssetRegistry.GetAssets(Filter, Assets);
		Test.TestTrue(TEXT("T-ENG-17 Audited materials/functions under /Game/Core & /Game/VFX > 0"), Assets.Num() > 0);

		for (const FAssetData& Data : Assets)
		{
			UObject* Obj = Data.GetAsset();
			bool bHasTimeNode = false;
			if (const UMaterial* Mat = Cast<UMaterial>(Obj))
			{
				bHasTimeNode = HasUnpausableTimeExpressionT17(Mat->GetExpressions());
			}
			else if (const UMaterialFunction* Func = Cast<UMaterialFunction>(Obj))
			{
				bHasTimeNode = HasUnpausableTimeExpressionT17(Func->GetExpressions());
			}
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-17 Zero MaterialExpressionTime in %s"), *Data.GetObjectPathString()),
				bHasTimeNode);
		}
	}
#endif

	struct FMurimTextureAuditSpecT16
	{
		const TCHAR* AssetPath;
		TextureCompressionSettings Compression;
		bool bSrgb;
		TextureAddress Address;
		TextureGroup Group;
		bool bRequireAlphaChannel;
	};

	struct FMurimPbrTripletSpecT16
	{
		const TCHAR* Folder;
		const TCHAR* Stem;
		TextureAddress Address;
		bool bPreserveDiffuseAlpha;
	};

	struct FMurimMeshSlotAuditT16
	{
		const TCHAR* MeshPath;
		int32 MaxMaterials;
	};

	void VerifySingleTextureAuditT16(FAutomationTestBase& Test, const FMurimTextureAuditSpecT16& Spec)
	{
		const UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, Spec.AssetPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded texture %s"), Spec.AssetPath), Tex);
		if (!Tex)
		{
			return;
		}
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s CompressionSettings"), Spec.AssetPath),
			static_cast<uint8>(Tex->CompressionSettings.GetValue()),
			static_cast<uint8>(Spec.Compression));
		Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s SRGB"), Spec.AssetPath), static_cast<bool>(Tex->SRGB), Spec.bSrgb);
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s AddressX"), Spec.AssetPath),
			static_cast<uint8>(Tex->GetTextureAddressX()),
			static_cast<uint8>(Spec.Address));
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s AddressY"), Spec.AssetPath),
			static_cast<uint8>(Tex->GetTextureAddressY()),
			static_cast<uint8>(Spec.Address));
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s LODGroup"), Spec.AssetPath),
			static_cast<uint8>(Tex->LODGroup.GetValue()),
			static_cast<uint8>(Spec.Group));
#if WITH_EDITORONLY_DATA
		if (Spec.bRequireAlphaChannel)
		{
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-16 %s CompressionNoAlpha == false"), Spec.AssetPath),
				static_cast<bool>(Tex->CompressionNoAlpha));
		}
#endif
	}

	void VerifyRestagedTexturesT16(FAutomationTestBase& Test)
	{
		static const FMurimPbrTripletSpecT16 Triplets[] = {
			{TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Meadow"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Bench"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Rock"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Woodland"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Streambed"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Deciduous"), TA_Wrap, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Pine"), TA_Wrap, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Bamboo"), TA_Wrap, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Willow"), TA_Wrap, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Deciduous"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Pine"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Bamboo"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Willow"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Groundcover_Atlas"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Wildflower_Atlas"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Rocks"), TEXT("T_Rock_Mountain"), TA_Wrap, true},
			{TEXT("/Game/Environment/Assets/Debris"), TEXT("T_Woodland_Debris"), TA_Clamp, false},
			{TEXT("/Game/Environment/Assets/Aquatic"), TEXT("T_Aquatic_Flora"), TA_Clamp, false}
		};
		for (const FMurimPbrTripletSpecT16& Triplet : Triplets)
		{
			const FString DPath = FString::Printf(TEXT("%s/%s_D.%s_D"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
			const FString NPath = FString::Printf(TEXT("%s/%s_N.%s_N"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
			const FString OPath = FString::Printf(TEXT("%s/%s_ORM.%s_ORM"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
			VerifySingleTextureAuditT16(Test, {*DPath, TC_Default, true, Triplet.Address, TEXTUREGROUP_World, Triplet.bPreserveDiffuseAlpha});
			VerifySingleTextureAuditT16(Test, {*NPath, TC_Normalmap, false, Triplet.Address, TEXTUREGROUP_World, false});
			VerifySingleTextureAuditT16(Test, {*OPath, TC_Masks, false, Triplet.Address, TEXTUREGROUP_World, false});
		}

		// Confirm retired v0.1.3 T_Bamboo_CulmLeaf_* assets are absent (PC-03 / DEC-064)
		static const TCHAR* const RetiredBambooPackages[] = {
			TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"),
			TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"),
			TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM")
		};
		for (const TCHAR* RetiredPkg : RetiredBambooPackages)
		{
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-16 Retired asset absent: %s"), RetiredPkg),
				FPackageName::DoesPackageExist(RetiredPkg));
		}

		static const FMurimTextureAuditSpecT16 ExtraSpecs[] = {
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_H16.T_HomeValley_H16"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Flow.T_HomeValley_Mask_Flow"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Cavity.T_HomeValley_Mask_Cavity"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Talus.T_HomeValley_Mask_Talus"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf.T_HomeValley_Mask_ClearingTurf"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_FlowMap.T_Water_FlowMap"), TC_Default, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_Flow_N.T_Water_Flow_N"), TC_Normalmap, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_RippleDetail_N.T_Water_RippleDetail_N"), TC_Normalmap, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_BankFrost_D.T_Water_BankFrost_D"), TC_Default, true, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM.T_Water_BankFrost_ORM"), TC_Masks, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Water/T_Water_BoulderFoam_D.T_Water_BoulderFoam_D"), TC_Default, true, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Core/T_Weather_SnowBreakup_ORM.T_Weather_SnowBreakup_ORM"), TC_Masks, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Core/T_Weather_PuddleNoise_ORM.T_Weather_PuddleNoise_ORM"), TC_Masks, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/Core/T_Weather_SnowSparkle_N.T_Weather_SnowSparkle_N"), TC_Normalmap, false, TA_Wrap, TEXTUREGROUP_World, false},
			{TEXT("/Game/VFX/T_VFX_WaterRipple_N.T_VFX_WaterRipple_N"), TC_Normalmap, false, TA_Clamp, TEXTUREGROUP_Effects, false}
		};
		for (const FMurimTextureAuditSpecT16& Spec : ExtraSpecs)
		{
			VerifySingleTextureAuditT16(Test, Spec);
		}
	}

	void VerifyUncroppedWaterMeshesT16(FAutomationTestBase& Test)
	{
		const UStaticMesh* StreamMesh = LoadObject<UStaticMesh>(
			nullptr, TEXT("/Game/Environment/Assets/Water/SM_StreamRibbon_01.SM_StreamRibbon_01"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded SM_StreamRibbon_01"), StreamMesh);
		if (StreamMesh)
		{
			const FVector Ext = StreamMesh->GetBounds().BoxExtent;
			const double SpanCm = FMath::Max(Ext.X, Ext.Y) * 2.0;
			const double HeightCm = Ext.Z * 2.0;
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-16 SM_StreamRibbon_01 uncropped span >= 182000 cm (got %.1f)"), SpanCm),
				SpanCm >= 182000.0);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-16 SM_StreamRibbon_01 height in [12600, 15400] cm (got %.1f)"), HeightCm),
				HeightCm >= 12600.0 && HeightCm <= 15400.0);
		}

		const UStaticMesh* PoolMesh = LoadObject<UStaticMesh>(
			nullptr, TEXT("/Game/Environment/Assets/Water/SM_NaturalPool_01.SM_NaturalPool_01"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded SM_NaturalPool_01"), PoolMesh);
		if (PoolMesh)
		{
			const FVector Ext = PoolMesh->GetBounds().BoxExtent;
			const double RadiusCm = FMath::Max(Ext.X, Ext.Y);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-16 SM_NaturalPool_01 radius <= 9200 cm (got %.1f)"), RadiusCm),
				RadiusCm <= 9200.0 + 1.0);
		}
	}

	struct FMurimScalarCheckT16
	{
		const TCHAR* MatPath;
		const TCHAR* ParamName;
		float MinVal;
		float MaxVal;
	};

	void VerifyDaytimeMaterialScalarsT16(FAutomationTestBase& Test)
	{
		static const FMurimScalarCheckT16 Checks[] = {
			{TEXT("/Game/Core/M_MurimFoliage.M_MurimFoliage"), TEXT("CrownAOMin"), 0.40f, 0.50f},
			{TEXT("/Game/Core/M_MurimFoliage.M_MurimFoliage"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous"), TEXT("CrownAOMin"), 0.40f, 0.50f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow"), TEXT("CrownAOMin"), 0.40f, 0.52f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Pine.MI_Foliage_Pine"), TEXT("CrownAOMin"), 0.35f, 0.48f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Pine.MI_Foliage_Pine"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo"), TEXT("CrownAOMin"), 0.42f, 0.55f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover.MI_Foliage_Groundcover"), TEXT("CrownAOMin"), 0.55f, 0.70f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover.MI_Foliage_Groundcover"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
			{TEXT("/Game/Core/M_MurimWater.M_MurimWater"), TEXT("WaterBaseSpecular"), 0.45f, 0.60f},
			{TEXT("/Game/Environment/Assets/Water/MI_Water_Stream.MI_Water_Stream"), TEXT("WaterBaseSpecular"), 0.45f, 0.60f},
			{TEXT("/Game/Environment/Assets/Water/MI_Water_Pool.MI_Water_Pool"), TEXT("WaterBaseSpecular"), 0.45f, 0.60f},
			{TEXT("/Game/Core/M_MurimLandscape.M_MurimLandscape"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
			{TEXT("/Game/Core/M_MurimRock.M_MurimRock"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
			{TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
			{TEXT("/Game/Environment/Assets/Ground/MI_HorizonRidge.MI_HorizonRidge"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
			{TEXT("/Game/Core/M_MurimGrass.M_MurimGrass"), TEXT("RvtTipBlendWeight"), 0.25f, 0.42f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall.MI_Foliage_GrassTall"), TEXT("RvtTipBlendWeight"), 0.25f, 0.42f},
			{TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf.MI_Foliage_ClearingTurf"), TEXT("RvtTipBlendWeight"), 0.25f, 0.42f}
		};
		for (const FMurimScalarCheckT16& Entry : Checks)
		{
			UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, Entry.MatPath);
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), Entry.MatPath), Mat);
			if (!Mat)
			{
				continue;
			}
			float Val = 0.0f;
			const bool bFound = Mat->GetScalarParameterValue(FName(Entry.ParamName), Val);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-16 %s.%s in [%.2f, %.2f] (got %.3f)"), Entry.MatPath, Entry.ParamName, Entry.MinVal, Entry.MaxVal, Val),
				bFound && Val >= Entry.MinVal - 1e-4f && Val <= Entry.MaxVal + 1e-4f);
		}
	}

	void VerifySingleBarkInstanceT16(
		FAutomationTestBase& Test,
		UMaterialInterface* BarkParent,
		const TCHAR* MiPath,
		const TCHAR* ExpectedStem,
		bool bExpectWaxyAniso)
	{
		UMaterialInterface* Mi = LoadObject<UMaterialInterface>(nullptr, MiPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), MiPath), Mi);
		if (!Mi)
		{
			return;
		}
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s BaseMaterial == M_MurimBark"), MiPath),
			Mi->GetBaseMaterial(),
			BarkParent ? BarkParent->GetBaseMaterial() : nullptr);
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-16 %s BLEND_Opaque"), MiPath),
			static_cast<uint8>(Mi->GetBlendMode()),
			static_cast<uint8>(EBlendMode::BLEND_Opaque));

		static const TCHAR* const TexParamNames[] = {TEXT("BarkAlbedo"), TEXT("BarkNormal"), TEXT("BarkORM")};
		for (const TCHAR* ParamName : TexParamNames)
		{
			UTexture* BoundTex = nullptr;
			const bool bFound = Mi->GetTextureParameterValue(FName(ParamName), BoundTex) && BoundTex != nullptr;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s %s bound"), MiPath, ParamName), bFound);
			if (bFound)
			{
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-16 %s %s matches %s"), MiPath, ParamName, ExpectedStem),
					BoundTex->GetName().StartsWith(ExpectedStem));
			}
		}

		float UvTiling = 0.0f;
		float WaxyAniso = -1.0f;
		FLinearColor SssTint;
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-16 %s UVTilingScale > 0"), MiPath),
			Mi->GetScalarParameterValue(FName(TEXT("UVTilingScale")), UvTiling) && UvTiling > 0.0f);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-16 %s WaxyAnisotropy present"), MiPath),
			Mi->GetScalarParameterValue(FName(TEXT("WaxyAnisotropy")), WaxyAniso)
				&& (bExpectWaxyAniso ? (WaxyAniso > 0.0f) : FMath::IsNearlyZero(WaxyAniso, 1e-4f)));
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-16 %s SubsurfaceTint present"), MiPath),
			Mi->GetVectorParameterValue(FName(TEXT("SubsurfaceTint")), SssTint));
	}

	void VerifyBarkMaterialInstancesT16(FAutomationTestBase& Test)
	{
		UMaterialInterface* BarkMaster = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimBark.M_MurimBark"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded M_MurimBark"), BarkMaster);
		if (BarkMaster)
		{
			Test.TestEqual(
				TEXT("T-ENG-16 M_MurimBark BLEND_Opaque"),
				static_cast<uint8>(BarkMaster->GetBlendMode()),
				static_cast<uint8>(EBlendMode::BLEND_Opaque));
		}

		VerifySingleBarkInstanceT16(Test, BarkMaster, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous.MI_Bark_Deciduous"), TEXT("T_Bark_Deciduous"), false);
		VerifySingleBarkInstanceT16(Test, BarkMaster, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Pine.MI_Bark_Pine"), TEXT("T_Bark_Pine"), false);
		VerifySingleBarkInstanceT16(Test, BarkMaster, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Bamboo.MI_Bark_Bamboo"), TEXT("T_Bark_Bamboo"), true);
		VerifySingleBarkInstanceT16(Test, BarkMaster, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Willow.MI_Bark_Willow"), TEXT("T_Bark_Willow"), false);

		UMaterialInterface* DebrisMi = LoadObject<UMaterialInterface>(
			nullptr,
			TEXT("/Game/Environment/Assets/Debris/MI_Debris_Solid.MI_Debris_Solid"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded MI_Debris_Solid"), DebrisMi);
		UMaterialInterface* RockMi = LoadObject<UMaterialInterface>(
			nullptr,
			TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded MI_Rock_Mountain"), RockMi);
#if WITH_EDITORONLY_DATA
		if (DebrisMi)
		{
			bool bUseUv0 = false;
			FGuid SwitchGuid;
			Test.TestTrue(
				TEXT("T-ENG-16 MI_Debris_Solid bUseUV0Mode == true (Clamp atlas)"),
				DebrisMi->GetStaticSwitchParameterValue(FName(TEXT("bUseUV0Mode")), bUseUv0, SwitchGuid) && bUseUv0);
		}
		if (RockMi)
		{
			bool bUseUv0 = true;
			FGuid SwitchGuid;
			Test.TestTrue(
				TEXT("T-ENG-16 MI_Rock_Mountain bUseUV0Mode == false (Triplanar)"),
				RockMi->GetStaticSwitchParameterValue(FName(TEXT("bUseUV0Mode")), bUseUv0, SwitchGuid) && !bUseUv0);
		}
#endif
	}

	void VerifySingleMeshSlotAuditT16(
		FAutomationTestBase& Test,
		const FMurimMeshSlotAuditT16& Entry,
		UMaterialInterface* BarkMaster,
		UMaterialInterface* FoliageMaster)
	{
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Entry.MeshPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded mesh %s"), Entry.MeshPath), Mesh);
		if (!Mesh)
		{
			return;
		}
		const TArray<FStaticMaterial>& Mats = Mesh->GetStaticMaterials();
		if (Entry.MaxMaterials == 2)
		{
			const FStaticMeshRenderData* RenderData = Mesh->GetRenderData();
			const bool bHasLod0 = RenderData && RenderData->LODResources.Num() > 0;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s has LOD0 render data"), Entry.MeshPath), bHasLod0);
			if (bHasLod0)
			{
				const auto& Sections = RenderData->LODResources[0].Sections;
				Test.TestEqual(
					FString::Printf(TEXT("T-ENG-16 %s active LOD0 section count == 2"), Entry.MeshPath),
					Sections.Num(),
					2);
				UMaterialInterface* BarkBound = nullptr;
				UMaterialInterface* FoliageBound = nullptr;
				for (const FStaticMeshSection& Sec : Sections)
				{
					UMaterialInterface* SecMat = Mats.IsValidIndex(Sec.MaterialIndex) ? Mats[Sec.MaterialIndex].MaterialInterface.Get() : nullptr;
					if (SecMat && BarkMaster && SecMat->GetBaseMaterial() == BarkMaster->GetBaseMaterial())
					{
						BarkBound = SecMat;
					}
					else if (SecMat && FoliageMaster && SecMat->GetBaseMaterial() == FoliageMaster->GetBaseMaterial())
					{
						FoliageBound = SecMat;
					}
				}
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-16 %s LOD0 binds BLEND_Opaque M_MurimBark"), Entry.MeshPath),
					BarkBound && BarkBound->GetBlendMode() == EBlendMode::BLEND_Opaque);
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-16 %s LOD0 binds BLEND_Masked M_MurimFoliage"), Entry.MeshPath),
					FoliageBound && FoliageBound->GetBlendMode() == EBlendMode::BLEND_Masked);
			}
		}
		else
		{
			Test.TestEqual(
				FString::Printf(TEXT("T-ENG-16 %s material slot count == %d"), Entry.MeshPath, Entry.MaxMaterials),
				Mats.Num(),
				Entry.MaxMaterials);
		}
		for (int32 SlotIdx = 0; SlotIdx < Mats.Num(); ++SlotIdx)
		{
			Test.TestNotNull(
				FString::Printf(TEXT("T-ENG-16 %s slot %d bound"), Entry.MeshPath, SlotIdx),
				Mats[SlotIdx].MaterialInterface.Get());
		}
#if WITH_EDITOR
		for (int32 LodIdx = 0; LodIdx < Mesh->GetNumSourceModels(); ++LodIdx)
		{
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-16 %s LOD %d bGenerateLightmapUVs == false"), Entry.MeshPath, LodIdx),
				Mesh->GetSourceModel(LodIdx).BuildSettings.bGenerateLightmapUVs);
		}
#endif
	}

	void VerifyMeshSlotsAndDynamicUv1T16(FAutomationTestBase& Test)
	{
		UMaterialInterface* BarkMaster = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimBark.M_MurimBark"));
		UMaterialInterface* FoliageMaster = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimFoliage.M_MurimFoliage"));
		static const FMurimMeshSlotAuditT16 Meshes[] = {
			{TEXT("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing.SM_HorizonRidgeRing"), 1},
			{TEXT("/Game/VFX/SM_RidgeCloudBank_01.SM_RidgeCloudBank_01"), 1},
			{TEXT("/Game/Environment/Assets/Water/SM_StreamRibbon_01.SM_StreamRibbon_01"), 1},
			{TEXT("/Game/Environment/Assets/Water/SM_NaturalPool_01.SM_NaturalPool_01"), 1},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01.SM_Tree_Deciduous_01"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02.SM_Tree_Deciduous_02"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03.SM_Tree_Deciduous_03"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01.SM_Tree_Pine_01"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_02.SM_Tree_Pine_02"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01.SM_Bamboo_Grove_01"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02.SM_Bamboo_Grove_02"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01.SM_Tree_Willow_01"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_02.SM_Tree_Willow_02"), 2},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01.SM_Groundcover_Grass_01"), 1},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01"), 1},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01.SM_Groundcover_Wildflower_01"), 1},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01.SM_Groundcover_Reed_01"), 1},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01.SM_Groundcover_Shrub_01"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01.SM_Rock_Cliff_01"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02.SM_Rock_Cliff_02"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01.SM_Rock_Boulder_01"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02.SM_Rock_Boulder_02"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01.SM_Rock_Scree_01"), 1},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_02.SM_Rock_Scree_02"), 1},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_Fern_01.SM_Debris_Fern_01"), 1},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01.SM_Debris_FallenLog_01"), 1},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_GroundStone_01.SM_Debris_GroundStone_01"), 1},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01.SM_Debris_CobbleScatter_01"), 1},
			{TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01.SM_Aquatic_WaterLily_01"), 1},
			{TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01.SM_Aquatic_SubmergedRush_01"), 1}
		};
		for (const FMurimMeshSlotAuditT16& Entry : Meshes)
		{
			VerifySingleMeshSlotAuditT16(Test, Entry, BarkMaster, FoliageMaster);
		}
	}

	void VerifyMultiSlotBindingHelperT16(FAutomationTestBase& Test)
	{
		UMaterialInterface* BarkMi = LoadObject<UMaterialInterface>(
			nullptr,
			TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous.MI_Bark_Deciduous"));
		UMaterialInterface* FoliageMi = LoadObject<UMaterialInterface>(nullptr, MurimAssetPaths::FoliageDeciduousMi);
		UMaterialInterface* RockMi = LoadObject<UMaterialInterface>(
			nullptr,
			TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"));
		Test.TestNotNull(TEXT("T-ENG-16 Bark MI available for 2-slot binding"), BarkMi);
		Test.TestNotNull(TEXT("T-ENG-16 Foliage MI available for 2-slot binding"), FoliageMi);
		Test.TestNotNull(TEXT("T-ENG-16 Rock MI available for 1-slot binding"), RockMi);
		if (!BarkMi || !FoliageMi || !RockMi)
		{
			return;
		}

		UStaticMesh* OneSlotMesh = NewObject<UStaticMesh>(GetTransientPackage());
		TArray<FStaticMaterial> OneSlotMats;
		OneSlotMats.Add(FStaticMaterial(RockMi, FName(TEXT("Single"))));
		OneSlotMesh->SetStaticMaterials(OneSlotMats);
#if WITH_EDITOR
		OneSlotMesh->SetMaterial(0, RockMi);
#endif
		Test.TestEqual(TEXT("T-ENG-16 1-slot mesh slot count == 1"), OneSlotMesh->GetStaticMaterials().Num(), 1);
		Test.TestEqual(TEXT("T-ENG-16 1-slot mesh Slot 0 == RockMi"), OneSlotMesh->GetMaterial(0), RockMi);

		UStaticMesh* TwoSlotMesh = NewObject<UStaticMesh>(GetTransientPackage());
		TArray<FStaticMaterial> TwoSlotMats;
		TwoSlotMats.Add(FStaticMaterial(BarkMi, FName(TEXT("MI_Bark_Wrap"))));
		TwoSlotMats.Add(FStaticMaterial(FoliageMi, FName(TEXT("MI_Foliage_Clamp"))));
		TwoSlotMesh->SetStaticMaterials(TwoSlotMats);
#if WITH_EDITOR
		TwoSlotMesh->SetMaterial(0, BarkMi);
		TwoSlotMesh->SetMaterial(1, FoliageMi);
#endif
		Test.TestEqual(TEXT("T-ENG-16 2-slot mesh slot count == 2"), TwoSlotMesh->GetStaticMaterials().Num(), 2);
		Test.TestEqual(TEXT("T-ENG-16 2-slot mesh Slot 0 (Wrap) == BarkMi"), TwoSlotMesh->GetMaterial(0), BarkMi);
		Test.TestEqual(TEXT("T-ENG-16 2-slot mesh Slot 1 (Clamp) == FoliageMi"), TwoSlotMesh->GetMaterial(1), FoliageMi);
		Test.TestEqual(
			TEXT("T-ENG-16 2-slot Slot 0 is BLEND_Opaque"),
			static_cast<uint8>(TwoSlotMesh->GetMaterial(0)->GetBlendMode()),
			static_cast<uint8>(EBlendMode::BLEND_Opaque));
		Test.TestEqual(
			TEXT("T-ENG-16 2-slot Slot 1 is BLEND_Masked"),
			static_cast<uint8>(TwoSlotMesh->GetMaterial(1)->GetBlendMode()),
			static_cast<uint8>(EBlendMode::BLEND_Masked));
	}
}

// T-ENG-12: Full L_HomeValley + AMurimGameMode + UIThemeConfig.json integration lifecycle.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimFullIntegrationLifecycleT12Test,
	"MurimGame.Integration.T_ENG_12_HomeValleyFullLifecycle",
	GMurimIntegrationTestFlags)

bool FMurimFullIntegrationLifecycleT12Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	// Verify native ALandscape is present in L_HomeValley with zero legacy SM_HomeValleyTerrain fallback
	int32 NativeLandscapeCount = 0;
	bool bHasLegacyTerrainFallback = false;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		const FName ClassName = Actor->GetClass()->GetFName();
		if (ClassName == FName(TEXT("Landscape")))
		{
			++NativeLandscapeCount;
		}
		if (const AStaticMeshActor* MeshActor = Cast<AStaticMeshActor>(Actor))
		{
			const UStaticMeshComponent* MeshComp = MeshActor->GetStaticMeshComponent();
			const UStaticMesh* Mesh = MeshComp ? MeshComp->GetStaticMesh() : nullptr;
			const FString MeshName = Mesh ? Mesh->GetName() : FString();
			const FString ActorName = MeshActor->GetName();
			if (ActorName.Contains(TEXT("SM_HomeValleyTerrain"))
				|| MeshName.Contains(TEXT("SM_HomeValleyTerrain"))
				|| ActorName.Contains(TEXT("SM_HomeValleyStream"))
				|| MeshName.Contains(TEXT("SM_HomeValleyStream")))
			{
				bHasLegacyTerrainFallback = true;
			}
		}
	}
	TestTrue(TEXT("T-ENG-12 Native ALandscape present in L_HomeValley"), NativeLandscapeCount >= 1);
	TestFalse(TEXT("T-ENG-12 Zero SM_HomeValleyTerrain/SM_HomeValleyStream fallback"), bHasLegacyTerrainFallback);

	// Verify L_HomeValley terrain collision and UIThemeConfig.json loaded from disk
	double HomeTerrainZ = 0.0;
	TestTrue(TEXT("T-ENG-12 L_HomeValley terrain blocks ECC_MurimTerrain at Home"), Refs.Rig->TraceTerrainZ(-15000.0, 0.0, HomeTerrainZ));
	UMurimUIStyleHelper* Helper = Refs.UI->GetStyleHelper();
	TestTrue(TEXT("T-ENG-12 UIThemeConfig.json loaded from disk"), Helper && Helper->DidLoadFromDisk());

	// 1. Launch -> Title Screen (overlay + orbit drift + HUD hidden + clock inactive)
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 Launch"));

	// 2. Click Start -> fresh Year 1 Spring Day 1 07:30 Clear Normal Home
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	VerifyFreshSessionState(*this, Refs, TEXT("T-ENG-12 Start1"));

	// 3. Advance 2 days & move camera
	AdvanceTwoDaysAndMoveCamera(*this, Refs);

	// 4. Esc -> Return to Title (immediate Title restore, HUD hidden, clock inactive)
	Refs.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-12 Esc opens PauseMenu before ReturnToTitle"), static_cast<uint8>(Refs.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	Refs.UI->GetPauseMenuWidget()->ClickReturnToTitle();
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 ReturnToTitle"));

	// 5. Second Start -> fresh Year 1 Spring Day 1 07:30 Clear Normal Home reset
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	VerifyFreshSessionState(*this, Refs, TEXT("T-ENG-12 Start2"));

	// 6. Verify Quit trigger from both Esc menu and Title Screen
	VerifyDualQuitTriggers(*this, Refs);

	return !HasAnyErrors();
}

// T-ENG-15: v0.1.1 end-to-end 8-VFX pause-freeze, MurimCanopyShafts binding, and v0.1.0 UI preservation check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimEndToEndVfxAndUiPreservationT15Test,
	"MurimGame.Integration.T_ENG_15_EightVfxPauseFreezeAndUiPreservation",
	GMurimIntegrationTestFlags)

bool FMurimEndToEndVfxAndUiPreservationT15Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TestNotNull(
		TEXT("T-ENG-15 MPC_MurimWorldState asset loads cleanly"),
		LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcWorldState));
	VerifyPreservedUiAssetsT15(*this, Refs);

	if (UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget())
	{
		Title->ClickStart();
	}
#if !UE_BUILD_SHIPPING
	VerifyEightVfxBindingsAndPauseFreezeT15(*this, Refs);
#endif

	return !HasAnyErrors();
}

// T-ENG-17: Re-assembled v0.1.2 L_HomeValley renderer, RVT, Nanite, material graph, and UI/VFX parity audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimReassembledLevelRendererAuditT17Test,
	"MurimGame.Integration.T_ENG_17_HomeValleyRendererAndAssetAudit",
	GMurimIntegrationTestFlags)

bool FMurimReassembledLevelRendererAuditT17Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	VerifySkyLightAndPostProcessT17(*this, Refs.World);
	VerifyRvtTileCountT17(*this, TEXT("/Game/Core/RVT_HomeValley_Surface.RVT_HomeValley_Surface"), 9);
	VerifyRvtTileCountT17(*this, TEXT("/Game/Core/RVT_HomeValley_Height.RVT_HomeValley_Height"), 8);
	VerifyNaniteMeshesT17(*this);
#if WITH_EDITOR
	VerifyNoUnpausableMaterialTimeT17(*this);
#endif
	VerifyPreservedUiAssetsT15(*this, Refs);

	if (UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget())
	{
		Title->ClickStart();
	}
#if !UE_BUILD_SHIPPING
	VerifyEightVfxBindingsAndPauseFreezeT15(*this, Refs);
#endif

	return !HasAnyErrors();
}

// T-ENG-16: v0.1.5 restaged PBR, auxiliary Flow/Cavity/Talus masks, uncropped water, daytime scalars & multi-slot audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimRestagedPbrAndMultiSlotAuditT16Test,
	"MurimGame.Integration.T_ENG_16_RestagedPbrAndMultiSlotAudit",
	GMurimIntegrationTestFlags)

bool FMurimRestagedPbrAndMultiSlotAuditT16Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	VerifyRestagedTexturesT16(*this);
	VerifyUncroppedWaterMeshesT16(*this);
	VerifyDaytimeMaterialScalarsT16(*this);
	VerifyBarkMaterialInstancesT16(*this);
	VerifyMeshSlotsAndDynamicUv1T16(*this);
	VerifyMultiSlotBindingHelperT16(*this);
	VerifyPreservedUiAssetsT15(*this, Refs);

	return !HasAnyErrors();
}

namespace
{
	int32 CountPcgVolumeInstancesT19(const APCGVolume* Volume, FTransform* OutFirstInstanceXf = nullptr)
	{
		if (!Volume)
		{
			return 0;
		}
		int32 TotalInstances = 0;
		TArray<UInstancedStaticMeshComponent*> IsmComps;
		Volume->GetComponents(IsmComps);
		for (const UInstancedStaticMeshComponent* Ism : IsmComps)
		{
			if (!Ism || !Ism->GetStaticMesh())
			{
				continue;
			}
			const int32 Count = Ism->GetInstanceCount();
			if (Count > 0 && OutFirstInstanceXf && TotalInstances == 0)
			{
				Ism->GetInstanceTransform(0, *OutFirstInstanceXf, true);
			}
			TotalInstances += Count;
		}
		return TotalInstances;
	}

	APCGVolume* VerifyLivePcgVolumesT19(FAutomationTestBase& Test, UWorld* World)
	{
		static const TCHAR* const ExpectedGraphNames[8] = {
			TEXT("PCG_ValleyDeciduous"),
			TEXT("PCG_MountainPines"),
			TEXT("PCG_BambooGroves"),
			TEXT("PCG_WeepingWillows"),
			TEXT("PCG_ValleyGroundcover"),
			TEXT("PCG_RocksOutcrops"),
			TEXT("PCG_WoodlandDebris"),
			TEXT("PCG_AquaticFlora")
		};
		TSet<FString> MatchedGraphs;
		for (const TCHAR* GraphName : ExpectedGraphNames)
		{
			const FString GraphPath = FString::Printf(TEXT("/Game/Environment/PCG/%s.%s"), GraphName, GraphName);
			Test.TestNotNull(
				FString::Printf(TEXT("T-ENG-19 Loaded UPCGGraph %s"), GraphName),
				LoadObject<UPCGGraph>(nullptr, *GraphPath));
		}

		int32 VolumeCount = 0;
		APCGVolume* AquaticVolume = nullptr;
		for (TActorIterator<APCGVolume> It(World); It; ++It)
		{
			APCGVolume* Vol = *It;
			if (!Vol || !Vol->PCGComponent)
			{
				continue;
			}
			++VolumeCount;
			const UPCGGraph* Graph = Vol->PCGComponent->GetGraph();
			const FString GraphName = Graph ? Graph->GetName() : FString(TEXT("None"));
			MatchedGraphs.Add(GraphName);
			const int32 Instances = CountPcgVolumeInstancesT19(Vol);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-19 %s (%s) serialized instances > 0 (got %d)"), *Vol->GetName(), *GraphName, Instances),
				Instances > 0);
			if (GraphName == TEXT("PCG_AquaticFlora"))
			{
				AquaticVolume = Vol;
			}
		}
		Test.TestEqual(TEXT("T-ENG-19 Exactly 8 APCGVolume actors in L_HomeValley"), VolumeCount, 8);
		Test.TestEqual(TEXT("T-ENG-19 All 8 PCGGraph volumes matched"), MatchedGraphs.Num(), 8);
		return AquaticVolume;
	}

	void WaitForPcgCompletionT19(UWorld* World, UPCGSubsystem* PcgSub, UPCGComponent* PcgComp)
	{
		for (int32 Step = 0; Step < 200; ++Step)
		{
			if (!PcgComp->IsGenerating() && !PcgSub->IsAnyGraphCurrentlyExecuting())
			{
				break;
			}
			World->Tick(LEVELTICK_All, 0.05f);
			FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread);
			FPlatformProcess::Sleep(0.01f);
		}
	}

	void VerifyClearingExcludeDifferenceT19(FAutomationTestBase& Test, UWorld* World, APCGVolume* TargetVol)
	{
		UPCGSubsystem* PcgSub = UPCGSubsystem::GetInstance(World);
		Test.TestNotNull(TEXT("T-ENG-19 UPCGSubsystem active"), PcgSub);
		Test.TestNotNull(TEXT("T-ENG-19 AquaticFlora APCGVolume found for PCGDifference check"), TargetVol);
		if (!PcgSub || !TargetVol || !TargetVol->PCGComponent)
		{
			return;
		}

		FTransform SampleXf = FTransform::Identity;
		const int32 BeforeCount = CountPcgVolumeInstancesT19(TargetVol, &SampleXf);
		Test.TestTrue(TEXT("T-ENG-19 AquaticFlora before count > 0"), BeforeCount > 0);

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* ExcludeActor = World->SpawnActor<AActor>(AActor::StaticClass(), SampleXf.GetLocation(), FRotator::ZeroRotator, SpawnParams);
		Test.TestNotNull(TEXT("T-ENG-19 Spawned temporary MurimClearingExclude actor"), ExcludeActor);
		if (!ExcludeActor)
		{
			return;
		}

		UBoxComponent* ExcludeBox = NewObject<UBoxComponent>(ExcludeActor, TEXT("ExcludeBox"));
		ExcludeBox->SetBoxExtent(FVector(5000.0f, 5000.0f, 5000.0f));
		ExcludeBox->SetCollisionProfileName(TEXT("NoCollision"));
		ExcludeBox->SetWorldLocation(SampleXf.GetLocation());
		ExcludeActor->SetRootComponent(ExcludeBox);
		ExcludeActor->AddInstanceComponent(ExcludeBox);
		ExcludeBox->RegisterComponent();
		ExcludeActor->Tags.Add(FName(TEXT("MurimClearingExclude")));

		UPCGComponent* PcgComp = TargetVol->PCGComponent;
		const bool bPrevActivated = PcgComp->bActivated;
		PcgSub->FlushCache();
		PcgComp->bActivated = true;
		PcgComp->GenerateLocal(true);
		WaitForPcgCompletionT19(World, PcgSub, PcgComp);

		const int32 AfterCount = CountPcgVolumeInstancesT19(TargetVol);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-19 MurimClearingExclude subtracted instances (%d -> %d)"), BeforeCount, AfterCount),
			AfterCount < BeforeCount);

		ExcludeActor->Destroy();
		PcgSub->FlushCache();
		PcgComp->GenerateLocal(true);
		WaitForPcgCompletionT19(World, PcgSub, PcgComp);
		PcgComp->bActivated = bPrevActivated;
	}

	void VerifySubstrateNaniteAndOpaqueGrassT19(FAutomationTestBase& Test)
	{
		const IConsoleVariable* SubstrateCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Substrate"));
		const IConsoleVariable* AllowTessCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Nanite.AllowTessellation"));
		const IConsoleVariable* TessCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Nanite.Tessellation"));
		int32 ConfigAllowTess = 0;
		const bool bHasConfigAllowTess = GConfig
			&& GConfig->GetInt(TEXT("/Script/Engine.RendererSettings"), TEXT("r.Nanite.AllowTessellation"), ConfigAllowTess, GEngineIni);
		Test.TestTrue(TEXT("T-ENG-19 r.Substrate == 1"), SubstrateCvar && SubstrateCvar->GetInt() == 1);
		Test.TestTrue(
			TEXT("T-ENG-19 r.Nanite.AllowTessellation == 1 (CVar or RendererSettings)"),
			(AllowTessCvar && AllowTessCvar->GetInt() == 1) || (bHasConfigAllowTess && ConfigAllowTess == 1));
		Test.TestTrue(TEXT("T-ENG-19 r.Nanite.Tessellation == 1"), TessCvar && TessCvar->GetInt() == 1);

		UMaterialInterface* GrassMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimGrass.M_MurimGrass"));
		Test.TestNotNull(TEXT("T-ENG-19 Loaded M_MurimGrass"), GrassMat);
		if (GrassMat)
		{
			Test.TestEqual(
				TEXT("T-ENG-19 M_MurimGrass BLEND_Opaque"),
				static_cast<uint8>(GrassMat->GetBlendMode()),
				static_cast<uint8>(EBlendMode::BLEND_Opaque));
			FLinearColor TipTint;
			FLinearColor RootTint;
			float RvtNormW = 0.0f;
			float RvtAlbW = 0.0f;
			float WindMul = 0.0f;
			Test.TestTrue(TEXT("T-ENG-19 M_MurimGrass GrassBladeTipTint"), GrassMat->GetVectorParameterValue(FName(TEXT("GrassBladeTipTint")), TipTint));
			Test.TestTrue(TEXT("T-ENG-19 M_MurimGrass GrassBladeRootTint"), GrassMat->GetVectorParameterValue(FName(TEXT("GrassBladeRootTint")), RootTint));
			Test.TestTrue(TEXT("T-ENG-19 M_MurimGrass RvtNormalBlendWeight"), GrassMat->GetScalarParameterValue(FName(TEXT("RvtNormalBlendWeight")), RvtNormW));
			Test.TestTrue(TEXT("T-ENG-19 M_MurimGrass RvtAlbedoBlendWeight"), GrassMat->GetScalarParameterValue(FName(TEXT("RvtAlbedoBlendWeight")), RvtAlbW));
			Test.TestTrue(TEXT("T-ENG-19 M_MurimGrass WindSwayAmplitudeMultiplier"), GrassMat->GetScalarParameterValue(FName(TEXT("WindSwayAmplitudeMultiplier")), WindMul));
		}

		static const TCHAR* const GrassMeshes[2] = {
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01.SM_Groundcover_Grass_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01")
		};
		for (const TCHAR* MeshPath : GrassMeshes)
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath);
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-19 Loaded %s"), MeshPath), Mesh);
			if (Mesh)
			{
				Test.TestTrue(FString::Printf(TEXT("T-ENG-19 %s GetNumLODs() >= 2"), MeshPath), Mesh->GetNumLODs() >= 2);
				UMaterialInterface* Mat0 = Mesh->GetMaterial(0);
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-19 %s Slot 0 BLEND_Opaque M_MurimGrass"), MeshPath),
					Mat0 && Mat0->GetBlendMode() == EBlendMode::BLEND_Opaque
						&& (!GrassMat || Mat0->GetBaseMaterial() == GrassMat->GetBaseMaterial()));
			}
		}
	}

	void VerifyScalabilityPresetTransitionsT19(FAutomationTestBase& Test)
	{
		UMurimUserSettings* Settings = UMurimUserSettings::Get();
		Test.TestNotNull(TEXT("T-ENG-19 UMurimUserSettings valid"), Settings);
		if (!Settings)
		{
			return;
		}
		const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_19_Settings.ini"));
		IFileManager::Get().Delete(*TempIni, false, true);

		const EMurimGraphicsQualityPreset Presets[4] = {
			EMurimGraphicsQualityPreset::Medium,
			EMurimGraphicsQualityPreset::High,
			EMurimGraphicsQualityPreset::Epic,
			EMurimGraphicsQualityPreset::Cinematic
		};
		const float ExpectedViewScale[4] = {0.75f, 1.00f, 1.15f, 1.50f};
		const int32 ExpectedNaniteTess[4] = {0, 1, 1, 1};
		const IConsoleVariable* ViewScaleCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ViewDistanceScale"));
		const IConsoleVariable* TessCvar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Nanite.Tessellation"));
		for (int32 Idx = 0; Idx < 4; ++Idx)
		{
			const EMurimGraphicsQualityPreset Preset = Presets[Idx];
			FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
			DG.GraphicsQualityPreset = Preset;
			Settings->ApplyDisplayAndGraphicsSettings(DG, TempIni);
			Test.TestEqual(
				FString::Printf(TEXT("T-ENG-19 Preset %d ViewDistanceQuality"), static_cast<int32>(Preset)),
				Scalability::GetQualityLevels().ViewDistanceQuality,
				static_cast<int32>(Preset));
			if (ViewScaleCvar)
			{
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-19 Preset %d r.ViewDistanceScale == %.2f"), static_cast<int32>(Preset), ExpectedViewScale[Idx]),
					FMath::IsNearlyEqual(ViewScaleCvar->GetFloat(), ExpectedViewScale[Idx], 0.02f));
			}
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-19 Preset %d r.Nanite.Tessellation == %d"), static_cast<int32>(Preset), ExpectedNaniteTess[Idx]),
				TessCvar && TessCvar->GetInt() == ExpectedNaniteTess[Idx]);
		}

		FMurimDisplayGraphicsSettings HighDefaults;
		HighDefaults.GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
		Settings->ApplyDisplayAndGraphicsSettings(HighDefaults, TempIni);
		Test.TestEqual(
			TEXT("T-ENG-19 Restored High preset ViewDistanceQuality == 2"),
			Scalability::GetQualityLevels().ViewDistanceQuality,
			2);
		Test.TestTrue(
			TEXT("T-ENG-19 Restored High preset r.Nanite.Tessellation == 1"),
			TessCvar && TessCvar->GetInt() == 1);
		IFileManager::Get().Delete(*TempIni, false, true);
	}
}

// T-ENG-19: v0.1.4 live PCGGraph outputs, MurimClearingExclude difference, opaque M_MurimGrass, Substrate/Nanite Tessellation & scalability audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimLivePcgSubstrateAndScalabilityT19Test,
	"MurimGame.Integration.T_ENG_19_LivePcgSubstrateGrassAndScalability",
	GMurimIntegrationTestFlags)

bool FMurimLivePcgSubstrateAndScalabilityT19Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	APCGVolume* AquaticVol = VerifyLivePcgVolumesT19(*this, Refs.World);
	VerifyClearingExcludeDifferenceT19(*this, Refs.World, AquaticVol);
	VerifySubstrateNaniteAndOpaqueGrassT19(*this);
	VerifyScalabilityPresetTransitionsT19(*this);

	return !HasAnyErrors();
}

namespace
{
	struct FMurimTerrainGridT20
	{
		int32 Res = 2521;
		ETextureSourceFormat Format = TSF_Invalid;
		TArray64<uint8> Bytes;

		bool Load(const TCHAR* AssetPath)
		{
#if WITH_EDITORONLY_DATA
			UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, AssetPath);
			if (!Tex || Tex->Source.GetSizeX() != 2521 || Tex->Source.GetSizeY() != 2521)
			{
				return false;
			}
			Format = Tex->Source.GetFormat();
			return Tex->Source.GetMipData(Bytes, 0) && Bytes.Num() > 0;
#else
			return false;
#endif
		}

		float ReadNormPixel(int32 Col, int32 Row) const
		{
			const int32 Cx = FMath::Clamp(Col, 0, Res - 1);
			const int32 Cy = FMath::Clamp(Row, 0, Res - 1);
			const int64 Idx = static_cast<int64>(Cy) * Res + Cx;
			if (Format == TSF_G16 && (Idx * 2 + 1) < Bytes.Num())
			{
				const uint16 Val = static_cast<uint16>(Bytes[Idx * 2]) | (static_cast<uint16>(Bytes[Idx * 2 + 1]) << 8);
				return static_cast<float>(Val) / 65535.0f;
			}
			if (Format == TSF_G8 && Idx < Bytes.Num())
			{
				return static_cast<float>(Bytes[Idx]) / 255.0f;
			}
			if (Format == TSF_BGRA8 && (Idx * 4 + 2) < Bytes.Num())
			{
				return static_cast<float>(Bytes[Idx * 4 + 2]) / 255.0f;
			}
			return 0.0f;
		}

		float SampleMask(double XCm, double YCm) const
		{
			const int32 Col = FMath::Clamp(FMath::RoundToInt((XCm + 126000.0) / 100.0), 0, Res - 1);
			const int32 Row = FMath::Clamp(FMath::RoundToInt((YCm + 126000.0) / 100.0), 0, Res - 1);
			return ReadNormPixel(Col, Row);
		}

		double PixelHeightCm(int32 Col, int32 Row) const
		{
			const int64 Idx = static_cast<int64>(FMath::Clamp(Row, 0, Res - 1)) * Res + FMath::Clamp(Col, 0, Res - 1);
			if (Format == TSF_G16 && (Idx * 2 + 1) < Bytes.Num())
			{
				const uint16 Val = static_cast<uint16>(Bytes[Idx * 2]) | (static_cast<uint16>(Bytes[Idx * 2 + 1]) << 8);
				return ((static_cast<double>(Val) - 32768.0) / 128.0) * 100.0;
			}
			return 0.0;
		}

		double SampleHeightCm(double XCm, double YCm) const
		{
			const double Fx = FMath::Clamp((XCm + 126000.0) / 100.0, 0.0, static_cast<double>(Res - 1));
			const double Fy = FMath::Clamp((YCm + 126000.0) / 100.0, 0.0, static_cast<double>(Res - 1));
			const int32 X0 = FMath::Min(Res - 2, static_cast<int32>(Fx));
			const int32 Y0 = FMath::Min(Res - 2, static_cast<int32>(Fy));
			const double Tx = Fx - X0;
			const double Ty = Fy - Y0;
			const double Top = FMath::Lerp(PixelHeightCm(X0, Y0), PixelHeightCm(X0 + 1, Y0), Tx);
			const double Bot = FMath::Lerp(PixelHeightCm(X0, Y0 + 1), PixelHeightCm(X0 + 1, Y0 + 1), Tx);
			return FMath::Lerp(Top, Bot, Ty);
		}
	};

	double PoolNormRadiusT20(double XCm, double YCm)
	{
		const double Pang = FMath::DegreesToRadians(-22.0);
		const double Cp = FMath::Cos(Pang);
		const double Sp = FMath::Sin(Pang);
		const double Dx = XCm - (-34000.0);
		const double Dy = YCm - 21000.0;
		const double Rxp = Dx * Cp - Dy * Sp;
		const double Ryp = Dx * Sp + Dy * Cp;
		const double Ang = FMath::Atan2(Ryp / 5800.0, Rxp / 7400.0);
		const double Wobble = 1.0 + 0.05 * FMath::Sin(Ang * 3.0 + 0.5) + 0.03 * FMath::Cos(Ang * 5.0 - 0.8);
		const double RxNorm = Rxp / 7400.0;
		const double RyNorm = Ryp / 5800.0;
		return FMath::Sqrt(RxNorm * RxNorm + RyNorm * RyNorm) / Wobble;
	}

	void VerifyStreamRibbonAndPokesT20(FAutomationTestBase& Test, UWorld* World, const FMurimTerrainGridT20& H16)
	{
		const AStaticMeshActor* StreamActor = nullptr;
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			const UStaticMeshComponent* Mc = It->GetStaticMeshComponent();
			const UStaticMesh* Sm = Mc ? Mc->GetStaticMesh() : nullptr;
			if (Sm && Sm->GetName() == TEXT("SM_StreamRibbon_01"))
			{
				StreamActor = *It;
				break;
			}
		}
		Test.TestNotNull(TEXT("T-ENG-20 Found SM_StreamRibbon_01 actor in L_HomeValley"), StreamActor);
		if (!StreamActor)
		{
			return;
		}
		const FBox WorldBox = StreamActor->GetComponentsBoundingBox(true);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-20 SM_StreamRibbon_01 MinX <= -124000 cm (got %.1f)"), WorldBox.Min.X),
			WorldBox.Min.X <= -124000.0);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-20 SM_StreamRibbon_01 MaxX >= +58000 cm (got %.1f)"), WorldBox.Max.X),
			WorldBox.Max.X >= 58000.0);

		const UStaticMeshComponent* Mc = StreamActor->GetStaticMeshComponent();
		const FStaticMeshRenderData* Rd = Mc && Mc->GetStaticMesh() ? Mc->GetStaticMesh()->GetRenderData() : nullptr;
		Test.TestTrue(TEXT("T-ENG-20 SM_StreamRibbon_01 LOD0 render data available"), Rd && Rd->LODResources.Num() > 0);
		if (!Rd || Rd->LODResources.Num() == 0)
		{
			return;
		}
		const FPositionVertexBuffer& PosBuf = Rd->LODResources[0].VertexBuffers.PositionVertexBuffer;
		const FColorVertexBuffer& ColBuf = Rd->LODResources[0].VertexBuffers.ColorVertexBuffer;
		const FTransform Xf = Mc->GetComponentTransform();
		const bool bHasColors = ColBuf.GetNumVertices() == PosBuf.GetNumVertices();
		int32 Checked = 0;
		int32 Pokes = 0;
		for (uint32 Idx = 0; Idx < PosBuf.GetNumVertices(); ++Idx)
		{
			if (bHasColors && ColBuf.VertexColor(Idx).R < 245)
			{
				continue;
			}
			const FVector Wp = Xf.TransformPosition(FVector(PosBuf.VertexPosition(Idx)));
			if (Wp.X < -125500.0 || Wp.X > 58500.0 || PoolNormRadiusT20(Wp.X, Wp.Y) < 1.15)
			{
				continue;
			}
			++Checked;
			if (Wp.Z <= H16.SampleHeightCm(Wp.X, Wp.Y))
			{
				++Pokes;
			}
		}
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 Checked interior water vertices > 0 (got %d)"), Checked), Checked > 0);
		Test.TestEqual(TEXT("T-ENG-20 SM_StreamRibbon_01 zero interior terrain pokes"), Pokes, 0);
	}

	void VerifyStreamSplineT20(FAutomationTestBase& Test, UWorld* World)
	{
		const USplineComponent* SplineComp = nullptr;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (It->ActorHasTag(FName(TEXT("MurimStreamSpline"))))
			{
				SplineComp = It->FindComponentByClass<USplineComponent>();
				break;
			}
		}
		Test.TestNotNull(TEXT("T-ENG-20 Found TAG_STREAM_SPLINE (MurimStreamSpline)"), SplineComp);
		if (!SplineComp)
		{
			return;
		}
		const float LenCm = SplineComp->GetSplineLength();
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 MurimStreamSpline length >= 210000 cm (got %.1f)"), LenCm), LenCm >= 210000.0f);

		constexpr int32 Samples = 200;
		double ArcXy = 0.0;
		FVector Prev = SplineComp->GetLocationAtDistanceAlongSpline(0.0f, ESplineCoordinateSpace::World);
		const FVector First = Prev;
		for (int32 I = 1; I <= Samples; ++I)
		{
			const float Dist = LenCm * (static_cast<float>(I) / static_cast<float>(Samples));
			const FVector Cur = SplineComp->GetLocationAtDistanceAlongSpline(Dist, ESplineCoordinateSpace::World);
			ArcXy += FVector2D::Distance(FVector2D(Prev.X, Prev.Y), FVector2D(Cur.X, Cur.Y));
			Prev = Cur;
		}
		const double ChordXy = FVector2D::Distance(FVector2D(First.X, First.Y), FVector2D(Prev.X, Prev.Y));
		const double Sinuosity = (ChordXy > 1.0) ? (ArcXy / ChordXy) : 0.0;
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 MurimStreamSpline SI >= 1.18 (got %.3f)"), Sinuosity), Sinuosity >= 1.18);
	}

	void VerifyGrottoAndSouthernGorgeT20(FAutomationTestBase& Test, UWorld* World)
	{
		int32 GrottoRocks = 0;
		int32 SouthOccluders = 0;
		const FVector2D GrottoOrigin(58500.0, 47500.0);
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			const UStaticMeshComponent* Mc = It->GetStaticMeshComponent();
			const UStaticMesh* Sm = Mc ? Mc->GetStaticMesh() : nullptr;
			if (!Sm)
			{
				continue;
			}
			const FString Name = Sm->GetName();
			const FVector Loc = It->GetActorLocation();
			const bool bIsCliffOrBoulder = Name.StartsWith(TEXT("SM_Rock_Cliff_")) || Name.StartsWith(TEXT("SM_Rock_Boulder_"));
			const bool bIsScreeOrPine = Name.StartsWith(TEXT("SM_Rock_Scree_")) || Name.StartsWith(TEXT("SM_Tree_Pine_"));
#if WITH_EDITORONLY_DATA
			const bool bNanite = Sm->GetNaniteSettings().bEnabled;
#else
			const bool bNanite = Sm->HasValidNaniteData();
#endif
			if (bIsCliffOrBoulder && bNanite && FVector2D::Distance(FVector2D(Loc.X, Loc.Y), GrottoOrigin) <= 6500.0)
			{
				++GrottoRocks;
			}
			if ((bIsCliffOrBoulder || bIsScreeOrPine) && Loc.X < -88000.0)
			{
				++SouthOccluders;
			}
		}
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 NE springhead grotto Nanite rocks >= 3 (got %d)"), GrottoRocks), GrottoRocks >= 3);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 Southern canyon bend occluders >= 6 (got %d)"), SouthOccluders), SouthOccluders >= 6);
	}

#if WITH_EDITOR
	void VerifyLandscapeSamplersT20(FAutomationTestBase& Test)
	{
		UMaterial* LandMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimLandscape.M_MurimLandscape"));
		Test.TestNotNull(TEXT("T-ENG-20 Loaded M_MurimLandscape"), LandMat);
		if (!LandMat)
		{
			return;
		}
		bool bWrapShared = false;
		bool bClampShared = false;
		int32 SampleNodes = 0;
		TSet<const UTexture*> UnsharedTextures;
		for (const TObjectPtr<UMaterialExpression>& Expr : LandMat->GetExpressions())
		{
			const UMaterialExpressionTextureSample* Ts = Cast<UMaterialExpressionTextureSample>(Expr.Get());
			if (!Ts)
			{
				continue;
			}
			++SampleNodes;
			if (Ts->SamplerSource == SSM_Wrap_WorldGroupSettings)
			{
				bWrapShared = true;
			}
			else if (Ts->SamplerSource == SSM_Clamp_WorldGroupSettings)
			{
				bClampShared = true;
			}
			else if (Ts->SamplerSource == SSM_FromTextureAsset && Ts->Texture)
			{
				UnsharedTextures.Add(Ts->Texture);
			}
		}
		const int32 EstimatedSamplers = (bWrapShared ? 1 : 0) + (bClampShared ? 1 : 0) + UnsharedTextures.Num();
		Test.TestTrue(FString::Printf(TEXT("T-ENG-20 M_MurimLandscape texture samples >= 18 (got %d)"), SampleNodes), SampleNodes >= 18);
		Test.TestTrue(TEXT("T-ENG-20 M_MurimLandscape uses shared Wrap & Clamp samplers"), bWrapShared && bClampShared);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-20 M_MurimLandscape authored samplers <= 14 (got %d)"), EstimatedSamplers),
			EstimatedSamplers > 0 && EstimatedSamplers <= 14);

		if (FMaterialResource* Res = LandMat->GetMaterialResource(GMaxRHIShaderPlatform))
		{
			if (!Res->IsGameThreadShaderMapComplete())
			{
				LandMat->CacheShaders(EMaterialShaderPrecompileMode::Synchronous);
			}
			const int32 CompiledSamplers = Res->GetSamplerUsage();
			if (CompiledSamplers >= 0)
			{
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-20 M_MurimLandscape compiled samplers <= 14 (got %d)"), CompiledSamplers),
					CompiledSamplers <= 14);
			}
		}
	}
#endif

#if !UE_BUILD_SHIPPING
	void VerifySummerNoonSunAndShadersT20(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
	{
		if (UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget())
		{
			Title->ClickStart();
		}
		Refs.TW->ForceClockState(1, EMurimSeason::Summer, 3, 1200);
		Refs.TW->ForceWeather(EMurimWeatherState::Clear, true);
		Refs.TW->SetPaused(false);
		Refs.TW->Tick(0.05f);

		const ADirectionalLight* SunActor = nullptr;
		for (TActorIterator<ADirectionalLight> It(Refs.World); It; ++It)
		{
			if (It->ActorHasTag(MurimSceneTags::SunLight))
			{
				SunActor = *It;
				break;
			}
		}
		Test.TestNotNull(TEXT("T-ENG-20 Found MurimSun ADirectionalLight"), SunActor);
		if (SunActor)
		{
			const UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent());
			const double SunUpZ = -SunActor->GetActorForwardVector().Z;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-20 Summer noon SunLight MaxUpZ <= 0.815 (got %.4f)"), SunUpZ), SunUpZ <= 0.815);
			Test.TestTrue(TEXT("T-ENG-20 SunLight bCastCloudShadows == true"), SunComp && static_cast<bool>(SunComp->bCastCloudShadows));
		}

		const UMaterialInterface* WaterMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimWater.M_MurimWater"));
		float WaterSpec = 0.0f;
		Test.TestTrue(
			TEXT("T-ENG-20 M_MurimWater WaterBaseSpecular >= 0.45"),
			WaterMat && WaterMat->GetScalarParameterValue(FName(TEXT("WaterBaseSpecular")), WaterSpec) && WaterSpec >= 0.45f);

#if WITH_EDITOR
		VerifyLandscapeSamplersT20(Test);
#endif
	}
#endif

	void VerifyClearingCoreAndFringeT20(FAutomationTestBase& Test, UWorld* World, const FMurimTerrainGridT20& ClearingMask)
	{
		int32 CoreViolations = 0;
		int32 FringeShrubs = 0;
		int32 FringeWildflowers = 0;
		for (TActorIterator<APCGVolume> It(World); It; ++It)
		{
			TArray<UInstancedStaticMeshComponent*> IsmComps;
			It->GetComponents(IsmComps);
			for (const UInstancedStaticMeshComponent* Ism : IsmComps)
			{
				const UStaticMesh* Sm = Ism ? Ism->GetStaticMesh() : nullptr;
				if (!Sm || Ism->GetInstanceCount() <= 0)
				{
					continue;
				}
				const FString Name = Sm->GetName();
				const bool bProtected = Name.StartsWith(TEXT("SM_Tree_")) || Name.StartsWith(TEXT("SM_Bamboo_Grove_"))
					|| Name.StartsWith(TEXT("SM_Rock_Boulder_")) || Name.StartsWith(TEXT("SM_Rock_Cliff_"));
				const bool bShrub = (Name == TEXT("SM_Groundcover_Shrub_01"));
				const bool bWildflower = (Name == TEXT("SM_Groundcover_Wildflower_01"));
				if (!bProtected && !bShrub && !bWildflower)
				{
					continue;
				}
				for (int32 I = 0; I < Ism->GetInstanceCount(); ++I)
				{
					FTransform Xf;
					Ism->GetInstanceTransform(I, Xf, true);
					const float Ct = ClearingMask.SampleMask(Xf.GetLocation().X, Xf.GetLocation().Y);
					CoreViolations += (bProtected && Ct >= 0.75f) ? 1 : 0;
					FringeShrubs += (bShrub && Ct >= 0.12f && Ct < 0.72f) ? 1 : 0;
					FringeWildflowers += (bWildflower && Ct >= 0.12f && Ct < 0.72f) ? 1 : 0;
				}
			}
		}
		Test.TestEqual(TEXT("T-ENG-20 EC-20 ClearingTurf >= 0.75 zero tree/boulder instances"), CoreViolations, 0);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-20 EC-20 fringe [0.12, 0.72) shrubs > 0 & wildflowers > 0 (%d / %d)"), FringeShrubs, FringeWildflowers),
			FringeShrubs > 0 && FringeWildflowers > 0);
	}
}

// T-ENG-20: v0.1.5 full-span fluvial endpoints, NE springhead grotto, southern gorge occlusion, Sun/shaders & EC-20 clearing audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimFullSpanFluvialGrottoGorgeAndClearingT20Test,
	"MurimGame.Integration.T_ENG_20_FullSpanFluvialGrottoGorgeAndClearingAudit",
	GMurimIntegrationTestFlags)

bool FMurimFullSpanFluvialGrottoGorgeAndClearingT20Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	FMurimTerrainGridT20 H16Grid;
	FMurimTerrainGridT20 ClearingGrid;
	TestTrue(TEXT("T-ENG-20 Loaded T_HomeValley_H16 grid"), H16Grid.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_H16.T_HomeValley_H16")));
	TestTrue(TEXT("T-ENG-20 Loaded T_HomeValley_Mask_ClearingTurf grid"), ClearingGrid.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf.T_HomeValley_Mask_ClearingTurf")));

	VerifyStreamRibbonAndPokesT20(*this, Refs.World, H16Grid);
	VerifyStreamSplineT20(*this, Refs.World);
	VerifyGrottoAndSouthernGorgeT20(*this, Refs.World);
#if !UE_BUILD_SHIPPING
	VerifySummerNoonSunAndShadersT20(*this, Refs);
#endif
	VerifyClearingCoreAndFringeT20(*this, Refs.World, ClearingGrid);

	return !HasAnyErrors();
}
