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
#include "Components/Button.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/AutomationTest.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraTypes.h"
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
#include "Materials/Material.h"
#include "Materials/MaterialExpressionTime.h"
#include "Materials/MaterialFunction.h"
#include "Modules/ModuleManager.h"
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
		}
		Test.TestTrue(TEXT("T-ENG-17 L_HomeValley contains APostProcessVolume"), PpvCount >= 1);
		Test.TestTrue(TEXT("T-ENG-17 PostProcessVolume ColorGradingIntensity == 0.0f (HDR ACES)"), bZeroColorGradingLut);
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
