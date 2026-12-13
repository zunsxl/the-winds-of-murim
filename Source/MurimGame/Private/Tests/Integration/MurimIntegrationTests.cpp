/*
 * Upstream Art-Pipeline Traceability (consumed by T-ENG-12 and T-ENG-15):
 * Staged and imported .uasset/.umap deliverables loaded by T-ENG-12 / T-ENG-15 are validated
 * upstream via `tools/art/lint_art.py --require-imported` across test-plan checks:
 *   LINT-ART-01, LINT-ART-02, LINT-ART-03, LINT-ART-04,
 *   LINT-ART-05, LINT-ART-06, LINT-ART-07, LINT-ART-08,
 *   LINT-ART-09, LINT-ART-10.
 */

#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimCollisionChannels.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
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
#include "Dom/JsonObject.h"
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
#include "Misc/Compression.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraTypes.h"
#include "PCGComponent.h"
#include "PCGGraph.h"
#include "PCGVolume.h"
#include "PhysicsEngine/AggregateGeom.h"
#include "PhysicsEngine/BodySetup.h"
#include "PhysicsEngine/BoxElem.h"
#include "PhysicsEngine/ConvexElem.h"
#include "PhysicsEngine/SphereElem.h"
#include "PhysicsEngine/SphylElem.h"
#include "Scalability.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Settings/MurimUserSettings.h"
#include "StaticMeshResources.h"
#include "Subsystems/PCGSubsystem.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPassTimeModalWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimReticlePromptWidget.h"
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
#include "Materials/MaterialExpressionConstant.h"
#include "Materials/MaterialExpressionCustom.h"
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
		AMurimGhostCamera* GhostCamera = nullptr;
		UMurimTimeWeatherSubsystem* TW = nullptr;
		UMurimUISubsystem* UI = nullptr;
		UMurimDoorRegistrySubsystem* DoorRegistry = nullptr;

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
			DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
			if (UI)
			{
				UI->EnsureUiInitialized();
			}
			GhostCamera = GM ? GM->GetGhostCamera() : nullptr;

			Test.TestNotNull(TEXT("T-ENG-12 L_HomeValley AMurimGameMode active"), GM);
			Test.TestNotNull(TEXT("T-ENG-12 AMurimPlayerController spawned"), PC);
			Test.TestNotNull(TEXT("T-ENG-12 AMurimGhostCamera active"), GhostCamera);
			Test.TestNotNull(TEXT("T-ENG-12 UMurimTimeWeatherSubsystem active"), TW);
			Test.TestNotNull(TEXT("T-ENG-12 UMurimUISubsystem active"), UI);
			Test.TestNotNull(TEXT("T-ENG-12 UMurimDoorRegistrySubsystem active"), DoorRegistry);
			return GM && PC && GhostCamera && TW && UI && DoorRegistry;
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
		Test.TestTrue(FString::Printf(TEXT("%s Camera in TitleDriftMode"), PhaseTag), Refs.GhostCamera->IsTitleDriftMode());

		const FMurimGhostCameraPose OrbitBefore = Refs.GhostCamera->GetPose();
		const uint64 TicksBefore = Refs.TW->GetClockModel().GetTotalTicks();
		for (int32 Step = 0; Step < 20; ++Step)
		{
			Refs.GhostCamera->StepCamera(0.05f, FMurimGhostCameraInput{});
			Refs.TW->Tick(0.05f);
		}
		const FMurimGhostCameraPose OrbitAfter = Refs.GhostCamera->GetPose();
		const double DriftDist = FVector::Dist(
			FVector(OrbitBefore.PositionCm.X, OrbitBefore.PositionCm.Y, OrbitBefore.PositionCm.Z),
			FVector(OrbitAfter.PositionCm.X, OrbitAfter.PositionCm.Y, OrbitAfter.PositionCm.Z));
		Test.TestTrue(FString::Printf(TEXT("%s Title drift moves smoothly"), PhaseTag), DriftDist > 20.0);
		Test.TestEqual(FString::Printf(TEXT("%s Clock remains inactive during Title drift"), PhaseTag), Refs.TW->GetClockModel().GetTotalTicks(), TicksBefore);
	}

	void VerifyFreshSessionState(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs, const TCHAR* PhaseTag)
	{
		UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget();
		UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget();
		UMurimCompassWidget* Compass = Refs.UI->GetCompassWidget();
		UMurimUserSettings* UserSettings = UMurimUserSettings::Get();
		const double ExpectedSavedSpeed = UserSettings ? UserSettings->GetBaseFlightSpeedCmPerSec() : 600.0;
		Test.TestEqual(
			FString::Printf(TEXT("%s SessionState == LiveCity"), PhaseTag),
			static_cast<uint8>(Refs.GM->GetSessionState()),
			static_cast<uint8>(EMurimGameSessionState::LiveCity));
		if (Title)
		{
			Test.TestEqual(
				FString::Printf(TEXT("%s TitleScreen collapsed"), PhaseTag),
				static_cast<uint8>(Title->GetVisibility()),
				static_cast<uint8>(ESlateVisibility::Collapsed));
		}
		Test.TestFalse(FString::Printf(TEXT("%s HUD hide flag cleared"), PhaseTag), Refs.GM->IsHudHidden());
		Test.TestTrue(FString::Printf(TEXT("%s HUD visible"), PhaseTag), Refs.UI->IsHudActuallyVisible());
		Test.TestTrue(
			FString::Printf(TEXT("%s Compass visible"), PhaseTag),
			Compass && Compass->GetVisibility() != ESlateVisibility::Collapsed);

		Test.TestEqual(FString::Printf(TEXT("%s Year == 1"), PhaseTag), Refs.TW->GetYear(), 1);
		Test.TestEqual(FString::Printf(TEXT("%s Season == Spring"), PhaseTag), static_cast<uint8>(Refs.TW->GetSeason()), static_cast<uint8>(EMurimSeason::Spring));
		Test.TestEqual(FString::Printf(TEXT("%s Day == 1"), PhaseTag), Refs.TW->GetDayOfSeason(), 1);
		Test.TestEqual(FString::Printf(TEXT("%s TickInDay == 14400 (08:00)"), PhaseTag), Refs.TW->GetTickInDay(), 14400);
		Test.TestEqual(FString::Printf(TEXT("%s DayPhase == Day"), PhaseTag), static_cast<uint8>(Refs.TW->GetDayPhase()), static_cast<uint8>(EMurimDayPhase::Day));
		Test.TestEqual(FString::Printf(TEXT("%s Weather == Clear"), PhaseTag), static_cast<uint8>(Refs.TW->GetDisplayWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
		Test.TestFalse(FString::Printf(TEXT("%s Clock running"), PhaseTag), Refs.TW->IsPaused());

		if (Hud)
		{
			Test.TestEqual(FString::Printf(TEXT("%s HUD calendar text"), PhaseTag), Hud->GetCalendarText(), FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
			Test.TestEqual(FString::Printf(TEXT("%s HUD day phase text"), PhaseTag), Hud->GetDayPhaseText(), FString(TEXT("Day")));
			Test.TestEqual(FString::Printf(TEXT("%s HUD weather text"), PhaseTag), Hud->GetWeatherText(), FString(TEXT("Clear")));
			Test.TestFalse(FString::Printf(TEXT("%s Lean HUD has zero buttons"), PhaseTag), Hud->HasAnyInteractiveButtons());
		}

		Test.TestFalse(FString::Printf(TEXT("%s Camera exited TitleDriftMode"), PhaseTag), Refs.GhostCamera->IsTitleDriftMode());
		const FMurimGhostCameraPose Pose = Refs.GhostCamera->GetPose();
		Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn X == -17200"), PhaseTag), FMath::IsNearlyEqual(Pose.PositionCm.X, -17200.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Y == -1800"), PhaseTag), FMath::IsNearlyEqual(Pose.PositionCm.Y, -1800.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Z == 390"), PhaseTag), FMath::IsNearlyEqual(Pose.PositionCm.Z, 390.0, 1.0));
		Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Yaw == 12"), PhaseTag), FMath::IsNearlyEqual(Pose.YawDeg, 12.0, 0.1));
		Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Pitch == -4"), PhaseTag), FMath::IsNearlyEqual(Pose.PitchDeg, -4.0, 0.1));
		Test.TestTrue(FString::Printf(TEXT("%s Speed == saved BaseFlightSpeed"), PhaseTag), FMath::IsNearlyEqual(Pose.ActiveSessionSpeedCmPerSec, ExpectedSavedSpeed, 0.5));

		for (AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
		{
			Test.TestTrue(
				FString::Printf(TEXT("%s Door %s reset to Closed"), PhaseTag, *Door->GetDoorId()),
				Door->GetDoorModel().IsFullyClosed());
		}
	}

	void MutateCitySessionStateT12(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs, AMurimDoorActor* TestDoor)
	{
		// Open a registered working door
		if (TestDoor)
		{
			TestDoor->ToggleDoor(Refs.GhostCamera);
			for (int32 Step = 0; Step < 20; ++Step)
			{
				Refs.TW->Tick(0.05f);
			}
			Test.TestFalse(TEXT("T-ENG-12 Working door opened prior to ReturnToTitle"), TestDoor->GetDoorModel().IsFullyClosed());
		}

		// Step flight speed, move camera, and rotate yaw
		const FMurimGhostCameraPose BeforeMove = Refs.GhostCamera->GetPose();
		Refs.PC->InjectSyntheticWheelSteps(2.0f);
		Refs.PC->InjectSyntheticKeyAxis(1, 0, 1, false, false);
		Refs.PC->InjectSyntheticMouseLook(FVector2D(150.0f, 0.0f));
		for (int32 Step = 0; Step < 20; ++Step)
		{
			Refs.PC->PlayerTick(0.05f);
		}
		Refs.PC->ClearHeldInputs();

		const FMurimGhostCameraPose AfterMove = Refs.GhostCamera->GetPose();
		const double MovedDist = FVector::Dist(
			FVector(BeforeMove.PositionCm.X, BeforeMove.PositionCm.Y, BeforeMove.PositionCm.Z),
			FVector(AfterMove.PositionCm.X, AfterMove.PositionCm.Y, AfterMove.PositionCm.Z));
		Test.TestTrue(TEXT("T-ENG-12 Camera moved away from Twin-Ford spawn"), MovedDist > 200.0);
		Test.TestTrue(TEXT("T-ENG-12 Camera speed stepped up"), AfterMove.ActiveSessionSpeedCmPerSec > 700.0);
		Test.TestTrue(TEXT("T-ENG-12 Camera yaw rotated"), FMath::Abs(AfterMove.YawDeg - BeforeMove.YawDeg) > 10.0);

		// Open Pass Time modal and confirm +1 Day
		Refs.GM->OpenPassTimeModal();
		UMurimPassTimeModalWidget* PassTimeModal = Refs.UI->GetPassTimeModalWidget();
		Test.TestNotNull(TEXT("T-ENG-12 PassTimeModalWidget valid"), PassTimeModal);
		if (PassTimeModal)
		{
			PassTimeModal->SelectPreset(EMurimPassTimePreset::PlusOneDay);
			PassTimeModal->ClickConfirm();
		}
		for (int32 Step = 0; Step < 14; ++Step)
		{
			Refs.UI->Tick(0.05f);
			Refs.TW->Tick(0.05f);
		}
		Test.TestEqual(TEXT("T-ENG-12 Pass Time +1 Day advanced to Day 2"), Refs.TW->GetDayOfSeason(), 2);
		if (UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget())
		{
			Test.TestEqual(TEXT("T-ENG-12 HUD reflects Day 2"), Hud->GetCalendarText(), FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 2")));
		}

		// Toggle HUD hidden via F10
		Refs.GM->ToggleHudVisibility();
		Test.TestTrue(TEXT("T-ENG-12 F10 sets bHudHidden"), Refs.GM->IsHudHidden());
		Test.TestFalse(TEXT("T-ENG-12 F10 hides HUD"), Refs.UI->IsHudActuallyVisible());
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
			&Theme.HudBarFramePath, &Theme.SunMoonDialBgPath, &Theme.SunMoonDialNeedlePath,
			&Theme.SeasonSpringIconPath, &Theme.SeasonSummerIconPath, &Theme.SeasonAutumnIconPath, &Theme.SeasonWinterIconPath,
			&Theme.WeatherClearIconPath, &Theme.WeatherMistIconPath, &Theme.WeatherRainIconPath, &Theme.WeatherSnowIconPath,
			&Theme.ModalFramePath, &Theme.DividerLinePath,
			&Theme.KeycapBadgePath, &Theme.CursorDefaultPath,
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
		Test.TestNotNull(TEXT("T-ENG-15 ReticlePromptWidget valid"), Refs.UI->GetReticlePromptWidget());
		Test.TestNotNull(TEXT("T-ENG-15 PassTimeModalWidget valid"), Refs.UI->GetPassTimeModalWidget());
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

	void VerifyNaniteMeshesT17(FAutomationTestBase& Test, UWorld* World)
	{
		static const TCHAR* const NaniteOnMeshPaths[] = {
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
		static const TCHAR* const NaniteOffMeshPaths[] = {
			TEXT("/Game/Environment/Assets/Debris/SM_Debris_Fern_01.SM_Debris_Fern_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01.SM_Tree_Deciduous_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02.SM_Tree_Deciduous_02"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03.SM_Tree_Deciduous_03"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01.SM_Tree_Pine_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_02.SM_Tree_Pine_02"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01.SM_Bamboo_Grove_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02.SM_Bamboo_Grove_02"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01.SM_Tree_Willow_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_02.SM_Tree_Willow_02"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01.SM_Groundcover_Grass_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01.SM_Groundcover_Wildflower_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01.SM_Groundcover_Reed_01"),
			TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01.SM_Groundcover_Shrub_01"),
			TEXT("/Game/Environment/Assets/Water/SM_StreamRibbon_01.SM_StreamRibbon_01"),
			TEXT("/Game/Environment/Assets/Water/SM_NaturalPool_01.SM_NaturalPool_01"),
			TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01.SM_Aquatic_WaterLily_01"),
			TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01.SM_Aquatic_SubmergedRush_01"),
			TEXT("/Game/Environment/Assets/Ground/SM_HorizonRidgeRing.SM_HorizonRidgeRing"),
			TEXT("/Game/VFX/SM_RidgeCloudBank_01.SM_RidgeCloudBank_01")
		};
		auto CheckMeshNanite = [&Test](const TCHAR* MeshPath, bool bExpectedNanite)
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath);
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-17 Loaded mesh %s"), MeshPath), Mesh);
			if (Mesh)
			{
#if WITH_EDITORONLY_DATA
				Test.TestEqual(
					FString::Printf(TEXT("T-ENG-17 NaniteSettings.bEnabled == %s on %s"), bExpectedNanite ? TEXT("true") : TEXT("false"), MeshPath),
					static_cast<bool>(Mesh->GetNaniteSettings().bEnabled),
					bExpectedNanite);
#else
				Test.TestEqual(
					FString::Printf(TEXT("T-ENG-17 HasValidNaniteData() == %s on %s"), bExpectedNanite ? TEXT("true") : TEXT("false"), MeshPath),
					Mesh->HasValidNaniteData(),
					bExpectedNanite);
#endif
			}
		};
		for (const TCHAR* MeshPath : NaniteOnMeshPaths)
		{
			CheckMeshNanite(MeshPath, true);
		}
		for (const TCHAR* MeshPath : NaniteOffMeshPaths)
		{
			CheckMeshNanite(MeshPath, false);
		}
		int32 LandscapeActorsAudited = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			const AActor* Actor = *It;
			if (!Actor)
			{
				continue;
			}
			const FName ClsName = Actor->GetClass()->GetFName();
			if (ClsName == FName(TEXT("Landscape")) || ClsName == FName(TEXT("LandscapeStreamingProxy")))
			{
				++LandscapeActorsAudited;
				const FBoolProperty* NaniteProp = FindFProperty<FBoolProperty>(Actor->GetClass(), TEXT("bEnableNanite"));
				const bool bLandscapeNanite = NaniteProp ? NaniteProp->GetPropertyValue_InContainer(Actor) : false;
				Test.TestFalse(
					FString::Printf(TEXT("T-ENG-17 Landscape Nanite OFF on %s"), *Actor->GetName()),
					bLandscapeNanite);
			}
		}
		Test.TestTrue(TEXT("T-ENG-17 Audited >= 1 Landscape actor for Nanite OFF"), LandscapeActorsAudited >= 1);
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
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Meadow.T_HomeValley_Mask_Meadow"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Bench.T_HomeValley_Mask_Bench"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Rock.T_HomeValley_Mask_Rock"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Woodland.T_HomeValley_Mask_Woodland"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Streambed.T_HomeValley_Mask_Streambed"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Flow.T_HomeValley_Mask_Flow"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Cavity.T_HomeValley_Mask_Cavity"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Talus.T_HomeValley_Mask_Talus"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf.T_HomeValley_Mask_ClearingTurf"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
			{TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Puddle.T_HomeValley_Mask_Puddle"), TC_Grayscale, false, TA_Clamp, TEXTUREGROUP_World, false},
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

	struct FMurimLgtVarietyInfo
	{
		UStaticMesh* Mesh = nullptr;
		float Density = 0.0f;
		int32 StartCull = 0;
		int32 EndCull = 0;
		float ScaleZMin = 0.0f;
		float ScaleZMax = 0.0f;
		uint32 WpoDisableDist = 0;
		bool bCastDynamicShadow = true;
		bool bReceivesDecals = true;
		bool bAlignToSurface = true;
	};

	bool ReadLgtVarieties(const TCHAR* AssetPath, TArray<FMurimLgtVarietyInfo>& OutVarieties)
	{
		OutVarieties.Reset();
		UObject* LgtObj = LoadObject<UObject>(nullptr, AssetPath);
		if (!LgtObj)
		{
			return false;
		}
		const FArrayProperty* ArrProp = FindFProperty<FArrayProperty>(LgtObj->GetClass(), TEXT("GrassVarieties"));
		if (!ArrProp)
		{
			return false;
		}
		const FStructProperty* ElemStruct = CastField<FStructProperty>(ArrProp->Inner);
		if (!ElemStruct || !ElemStruct->Struct)
		{
			return false;
		}
		const UScriptStruct* VarStruct = ElemStruct->Struct;
		FScriptArrayHelper ArrHelper(ArrProp, ArrProp->ContainerPtrToValuePtr<void>(LgtObj));

		const FObjectPropertyBase* MeshProp = FindFProperty<FObjectPropertyBase>(VarStruct, TEXT("GrassMesh"));
		const FStructProperty* DensityStructProp = FindFProperty<FStructProperty>(VarStruct, TEXT("GrassDensity"));
		const FStructProperty* StartCullProp = FindFProperty<FStructProperty>(VarStruct, TEXT("StartCullDistance"));
		const FStructProperty* EndCullProp = FindFProperty<FStructProperty>(VarStruct, TEXT("EndCullDistance"));
		const FStructProperty* ScaleZProp = FindFProperty<FStructProperty>(VarStruct, TEXT("ScaleZ"));
		const FUInt32Property* WpoProp = FindFProperty<FUInt32Property>(VarStruct, TEXT("InstanceWorldPositionOffsetDisableDistance"));
		const FBoolProperty* ShadowProp = FindFProperty<FBoolProperty>(VarStruct, TEXT("bCastDynamicShadow"));
		const FBoolProperty* DecalsProp = FindFProperty<FBoolProperty>(VarStruct, TEXT("bReceivesDecals"));
		const FBoolProperty* AlignProp = FindFProperty<FBoolProperty>(VarStruct, TEXT("AlignToSurface"));

		for (int32 Idx = 0; Idx < ArrHelper.Num(); ++Idx)
		{
			const void* ElemPtr = ArrHelper.GetRawPtr(Idx);
			FMurimLgtVarietyInfo Info;
			if (MeshProp)
			{
				Info.Mesh = Cast<UStaticMesh>(MeshProp->GetObjectPropertyValue_InContainer(ElemPtr));
			}
			if (DensityStructProp && DensityStructProp->Struct)
			{
				if (const FFloatProperty* DefFloat = FindFProperty<FFloatProperty>(DensityStructProp->Struct, TEXT("Default")))
				{
					Info.Density = DefFloat->GetPropertyValue_InContainer(DensityStructProp->ContainerPtrToValuePtr<void>(ElemPtr));
				}
			}
			if (StartCullProp && StartCullProp->Struct)
			{
				if (const FIntProperty* DefInt = FindFProperty<FIntProperty>(StartCullProp->Struct, TEXT("Default")))
				{
					Info.StartCull = DefInt->GetPropertyValue_InContainer(StartCullProp->ContainerPtrToValuePtr<void>(ElemPtr));
				}
			}
			if (EndCullProp && EndCullProp->Struct)
			{
				if (const FIntProperty* DefInt = FindFProperty<FIntProperty>(EndCullProp->Struct, TEXT("Default")))
				{
					Info.EndCull = DefInt->GetPropertyValue_InContainer(EndCullProp->ContainerPtrToValuePtr<void>(ElemPtr));
				}
			}
			if (ScaleZProp && ScaleZProp->Struct)
			{
				const void* SzPtr = ScaleZProp->ContainerPtrToValuePtr<void>(ElemPtr);
				if (const FFloatProperty* MinP = FindFProperty<FFloatProperty>(ScaleZProp->Struct, TEXT("Min")))
				{
					Info.ScaleZMin = MinP->GetPropertyValue_InContainer(SzPtr);
				}
				if (const FFloatProperty* MaxP = FindFProperty<FFloatProperty>(ScaleZProp->Struct, TEXT("Max")))
				{
					Info.ScaleZMax = MaxP->GetPropertyValue_InContainer(SzPtr);
				}
			}
			if (WpoProp)
			{
				Info.WpoDisableDist = WpoProp->GetPropertyValue_InContainer(ElemPtr);
			}
			if (ShadowProp)
			{
				Info.bCastDynamicShadow = ShadowProp->GetPropertyValue_InContainer(ElemPtr);
			}
			if (DecalsProp)
			{
				Info.bReceivesDecals = DecalsProp->GetPropertyValue_InContainer(ElemPtr);
			}
			if (AlignProp)
			{
				Info.bAlignToSurface = AlignProp->GetPropertyValue_InContainer(ElemPtr);
			}
			OutVarieties.Add(Info);
		}
		return true;
	}

#if WITH_EDITOR
	struct FMurimFbxHullT16
	{
		FString Kind;
		FBox Bounds = FBox(ForceInit);
	};

	struct FMurimFbxUvCornerT16
	{
		FVector3f Pos = FVector3f::ZeroVector;
		FVector2f Uv = FVector2f::ZeroVector;
	};

	struct FMurimFbxManifestT16
	{
		TArray<FMurimFbxHullT16> Hulls;
		TArray<FMurimFbxUvCornerT16> Uv1Corners;
	};

	struct FMurimFbxNodeT16
	{
		FString Name;
		TArray<FString> StrProps;
		TArray<int32> IntProps;
		TArray<double> DoubleArray;
		TArray<int32> IntArray;
		TArray<FMurimFbxNodeT16> Children;
	};

	bool ReadFbxTypedArrayT16(const uint8* Data, int64 DataLen, int64& Pos, char PType, TArray<double>& OutDoubles, TArray<int32>& OutInts)
	{
		if (Pos + 12 > DataLen)
		{
			return false;
		}
		uint32 ArrLen = 0;
		uint32 Encoding = 0;
		uint32 CompLen = 0;
		FMemory::Memcpy(&ArrLen, Data + Pos, 4);
		FMemory::Memcpy(&Encoding, Data + Pos + 4, 4);
		FMemory::Memcpy(&CompLen, Data + Pos + 8, 4);
		Pos += 12;
		if (Pos + static_cast<int64>(CompLen) > DataLen)
		{
			return false;
		}
		const uint32 ElemSize = (PType == 'd' || PType == 'l') ? 8u : ((PType == 'b') ? 1u : 4u);
		TArray<uint8> Uncompressed;
		const uint8* RawPtr = Data + Pos;
		const uint64 ExpectedBytes = static_cast<uint64>(ArrLen) * static_cast<uint64>(ElemSize);
		if (Encoding == 1 && ExpectedBytes > 0)
		{
			Uncompressed.SetNumUninitialized(static_cast<int32>(ExpectedBytes));
			if (!FCompression::UncompressMemory(NAME_Zlib, Uncompressed.GetData(), static_cast<int32>(ExpectedBytes), RawPtr, static_cast<int32>(CompLen)))
			{
				return false;
			}
			RawPtr = Uncompressed.GetData();
		}
		else if (ExpectedBytes > static_cast<uint64>(CompLen))
		{
			return false;
		}
		Pos += static_cast<int64>(CompLen);

		if (PType == 'd')
		{
			OutDoubles.SetNumUninitialized(static_cast<int32>(ArrLen));
			if (ArrLen > 0)
			{
				FMemory::Memcpy(OutDoubles.GetData(), RawPtr, static_cast<size_t>(ExpectedBytes));
			}
		}
		else if (PType == 'f')
		{
			OutDoubles.SetNumUninitialized(static_cast<int32>(ArrLen));
			for (uint32 I = 0; I < ArrLen; ++I)
			{
				float V = 0.0f;
				FMemory::Memcpy(&V, RawPtr + static_cast<size_t>(I) * 4, 4);
				OutDoubles[static_cast<int32>(I)] = static_cast<double>(V);
			}
		}
		else if (PType == 'i')
		{
			OutInts.SetNumUninitialized(static_cast<int32>(ArrLen));
			if (ArrLen > 0)
			{
				FMemory::Memcpy(OutInts.GetData(), RawPtr, static_cast<size_t>(ExpectedBytes));
			}
		}
		return true;
	}

	bool ParseFbxNodesT16(const uint8* Data, int64 Start, int64 End, uint32 Version, TArray<FMurimFbxNodeT16>& OutNodes)
	{
		const bool bIs64 = Version >= 7500;
		const int64 HdrSize = bIs64 ? 25 : 13;
		int64 Pos = Start;
		while (Pos + HdrSize <= End)
		{
			uint64 EndOffset = 0;
			uint64 NumProps = 0;
			uint64 PropListLen = 0;
			uint8 NameLen = 0;
			if (bIs64)
			{
				FMemory::Memcpy(&EndOffset, Data + Pos, 8);
				FMemory::Memcpy(&NumProps, Data + Pos + 8, 8);
				FMemory::Memcpy(&PropListLen, Data + Pos + 16, 8);
				NameLen = Data[Pos + 24];
			}
			else
			{
				uint32 E32 = 0, N32 = 0, P32 = 0;
				FMemory::Memcpy(&E32, Data + Pos, 4);
				FMemory::Memcpy(&N32, Data + Pos + 4, 4);
				FMemory::Memcpy(&P32, Data + Pos + 8, 4);
				NameLen = Data[Pos + 12];
				EndOffset = E32;
				NumProps = N32;
				PropListLen = P32;
			}
			if (EndOffset == 0 && NumProps == 0 && PropListLen == 0 && NameLen == 0)
			{
				break;
			}
			Pos += HdrSize;
			if (Pos + NameLen > End || static_cast<int64>(EndOffset) > End)
			{
				return false;
			}
			FMurimFbxNodeT16 Node;
			{
				FUTF8ToTCHAR Conv(reinterpret_cast<const ANSICHAR*>(Data + Pos), NameLen);
				Node.Name = FString(Conv.Length(), Conv.Get());
			}
			Pos += NameLen;
			const int64 PropsEnd = Pos + static_cast<int64>(PropListLen);
			if (PropsEnd > static_cast<int64>(EndOffset))
			{
				return false;
			}
			for (uint64 P = 0; P < NumProps && Pos < PropsEnd; ++P)
			{
				const char PType = static_cast<char>(Data[Pos++]);
				switch (PType)
				{
				case 'Y': Pos += 2; break;
				case 'C': Pos += 1; break;
				case 'I':
				{
					int32 Val = 0;
					if (Pos + 4 <= PropsEnd) { FMemory::Memcpy(&Val, Data + Pos, 4); }
					Node.IntProps.Add(Val);
					Pos += 4;
					break;
				}
				case 'F': Pos += 4; break;
				case 'D':
				case 'L': Pos += 8; break;
				case 'S':
				case 'R':
				{
					uint32 SLen = 0;
					if (Pos + 4 > PropsEnd) { return false; }
					FMemory::Memcpy(&SLen, Data + Pos, 4);
					Pos += 4;
					if (Pos + static_cast<int64>(SLen) > PropsEnd) { return false; }
					if (PType == 'S')
					{
						int32 CleanLen = 0;
						while (CleanLen < static_cast<int32>(SLen) && Data[Pos + CleanLen] != 0)
						{
							++CleanLen;
						}
						FUTF8ToTCHAR SConv(reinterpret_cast<const ANSICHAR*>(Data + Pos), CleanLen);
						Node.StrProps.Add(FString(SConv.Length(), SConv.Get()));
					}
					Pos += static_cast<int64>(SLen);
					break;
				}
				case 'f':
				case 'd':
				case 'i':
				case 'l':
				case 'b':
				{
					if (!ReadFbxTypedArrayT16(Data, PropsEnd, Pos, PType, Node.DoubleArray, Node.IntArray))
					{
						return false;
					}
					break;
				}
				default:
					return false;
				}
			}
			Pos = PropsEnd;
			if (Pos < static_cast<int64>(EndOffset))
			{
				if (!ParseFbxNodesT16(Data, Pos, static_cast<int64>(EndOffset), Version, Node.Children))
				{
					return false;
				}
			}
			Pos = static_cast<int64>(EndOffset);
			OutNodes.Add(MoveTemp(Node));
		}
		return true;
	}

	bool LoadStagedFbxManifestT16(const FString& RelFbxPath, bool bBotanical, FMurimFbxManifestT16& OutManifest)
	{
		OutManifest = FMurimFbxManifestT16{};
		const FString FullPath = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir(), RelFbxPath);
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *FullPath) || Bytes.Num() < 27)
		{
			return false;
		}
		uint32 Version = 0;
		FMemory::Memcpy(&Version, Bytes.GetData() + 23, 4);
		TArray<FMurimFbxNodeT16> RootNodes;
		if (!ParseFbxNodesT16(Bytes.GetData(), 27, Bytes.Num(), Version, RootNodes))
		{
			return false;
		}
		const FMurimFbxNodeT16* ObjectsNode = RootNodes.FindByPredicate([](const FMurimFbxNodeT16& N) { return N.Name == TEXT("Objects"); });
		if (!ObjectsNode)
		{
			return false;
		}
		for (const FMurimFbxNodeT16& Geom : ObjectsNode->Children)
		{
			if (Geom.Name != TEXT("Geometry") || Geom.StrProps.Num() < 2)
			{
				continue;
			}
			const FString GeomType = Geom.StrProps.Last();
			if (GeomType != TEXT("Mesh"))
			{
				continue;
			}
			const FString GeomName = Geom.StrProps[0];
			FString Kind;
			GeomName.Split(TEXT("_"), &Kind, nullptr);
			const bool bIsPrimitive = (Kind == TEXT("UCX") || Kind == TEXT("UCP") || Kind == TEXT("UBX") || Kind == TEXT("USP"));
			if (!bIsPrimitive && !bBotanical)
			{
				continue;
			}
			const FMurimFbxNodeT16* VertNode = Geom.Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("Vertices"); });
			if (!VertNode || VertNode->DoubleArray.Num() < 3)
			{
				continue;
			}
			TArray<FVector> Points;
			Points.Reserve(VertNode->DoubleArray.Num() / 3);
			for (int32 I = 0; I + 2 < VertNode->DoubleArray.Num(); I += 3)
			{
				Points.Emplace(-VertNode->DoubleArray[I + 1], -VertNode->DoubleArray[I], VertNode->DoubleArray[I + 2]);
			}
			if (bIsPrimitive)
			{
				FBox Bounds(ForceInit);
				for (const FVector& P : Points)
				{
					Bounds += P;
				}
				if (Kind == TEXT("UCP") || Kind == TEXT("USP"))
				{
					const FVector Center = Bounds.GetCenter();
					double Radius = 0.0;
					for (const FVector& P : Points)
					{
						const double D = (Kind == TEXT("UCP"))
							? FVector2D::Distance(FVector2D(P.X, P.Y), FVector2D(Center.X, Center.Y))
							: FVector::Distance(P, Center);
						Radius = FMath::Max(Radius, D);
					}
					Bounds.Min.X = Center.X - Radius;
					Bounds.Max.X = Center.X + Radius;
					Bounds.Min.Y = Center.Y - Radius;
					Bounds.Max.Y = Center.Y + Radius;
					if (Kind == TEXT("USP"))
					{
						Bounds.Min.Z = Center.Z - Radius;
						Bounds.Max.Z = Center.Z + Radius;
					}
				}
				OutManifest.Hulls.Add({Kind, Bounds});
			}
			else if (bBotanical)
			{
				const FMurimFbxNodeT16* Uv1Node = Geom.Children.FindByPredicate(
					[](const FMurimFbxNodeT16& C) { return C.Name == TEXT("LayerElementUV") && C.IntProps.Num() > 0 && C.IntProps[0] == 1; });
				const FMurimFbxNodeT16* PolyNode = Geom.Children.FindByPredicate(
					[](const FMurimFbxNodeT16& C) { return C.Name == TEXT("PolygonVertexIndex"); });
				if (!Uv1Node || !PolyNode)
				{
					continue;
				}
				const FMurimFbxNodeT16* UvDataNode = Uv1Node->Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("UV"); });
				const FMurimFbxNodeT16* UvIdxNode = Uv1Node->Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("UVIndex"); });
				const FMurimFbxNodeT16* MapNode = Uv1Node->Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("MappingInformationType"); });
				if (!UvDataNode || !MapNode || MapNode->StrProps.Num() == 0)
				{
					continue;
				}
				const FString& Mapping = MapNode->StrProps[0];
				const TArray<double>& RawUv = UvDataNode->DoubleArray;
				const TArray<int32>* UvIndices = UvIdxNode ? &UvIdxNode->IntArray : nullptr;
				const TArray<int32>& Polygons = PolyNode->IntArray;
				for (int32 I = 0; I < Polygons.Num(); ++I)
				{
					const int32 RawIdx = Polygons[I];
					const int32 VertIdx = (RawIdx >= 0) ? RawIdx : ~RawIdx;
					if (!Points.IsValidIndex(VertIdx))
					{
						continue;
					}
					const int32 Key = (Mapping == TEXT("ByVertice")) ? VertIdx : I;
					const int32 PairIdx = (UvIndices && UvIndices->IsValidIndex(Key)) ? (*UvIndices)[Key] : Key;
					if (PairIdx * 2 + 1 >= RawUv.Num())
					{
						continue;
					}
					const float U = static_cast<float>(RawUv[PairIdx * 2]);
					const float V = static_cast<float>(1.0 - RawUv[PairIdx * 2 + 1]);
					OutManifest.Uv1Corners.Add({FVector3f(Points[VertIdx]), FVector2f(U, V)});
				}
			}
		}
		return true;
	}

	FBox ComputeBodyElemBoundsT16(const FString& Kind, const void* ElemPtr)
	{
		if (Kind == TEXT("UCX"))
		{
			const FKConvexElem* Elem = static_cast<const FKConvexElem*>(ElemPtr);
			FBox B(ForceInit);
			for (const FVector& V : Elem->VertexData)
			{
				B += V;
			}
			return B;
		}
		if (Kind == TEXT("USP"))
		{
			const FKSphereElem* Elem = static_cast<const FKSphereElem*>(ElemPtr);
			const FVector Ext(Elem->Radius);
			return FBox(Elem->Center - Ext, Elem->Center + Ext);
		}
		if (Kind == TEXT("UCP"))
		{
			const FKSphylElem* Elem = static_cast<const FKSphylElem*>(ElemPtr);
			const FVector UpAxis = Elem->Rotation.RotateVector(FVector::UpVector);
			const FVector Ext(
				Elem->Radius + FMath::Abs(UpAxis.X) * (Elem->Length * 0.5),
				Elem->Radius + FMath::Abs(UpAxis.Y) * (Elem->Length * 0.5),
				Elem->Radius + FMath::Abs(UpAxis.Z) * (Elem->Length * 0.5));
			return FBox(Elem->Center - Ext, Elem->Center + Ext);
		}
		const FKBoxElem* Elem = static_cast<const FKBoxElem*>(ElemPtr);
		const FMatrix RotMat = FRotationMatrix(Elem->Rotation);
		const FVector Ax = RotMat.GetScaledAxis(EAxis::X);
		const FVector Ay = RotMat.GetScaledAxis(EAxis::Y);
		const FVector Az = RotMat.GetScaledAxis(EAxis::Z);
		const double Hx = Elem->X * 0.5;
		const double Hy = Elem->Y * 0.5;
		const double Hz = Elem->Z * 0.5;
		const FVector Ext(
			FMath::Abs(Ax.X) * Hx + FMath::Abs(Ay.X) * Hy + FMath::Abs(Az.X) * Hz,
			FMath::Abs(Ax.Y) * Hx + FMath::Abs(Ay.Y) * Hy + FMath::Abs(Az.Y) * Hz,
			FMath::Abs(Ax.Z) * Hx + FMath::Abs(Ay.Z) * Hy + FMath::Abs(Az.Z) * Hz);
		return FBox(Elem->Center - Ext, Elem->Center + Ext);
	}
#endif

	void VerifyCustomCollisionAndUv1ParityT16(FAutomationTestBase& Test)
	{
		struct FCollisionAndUvSpec
		{
			const TCHAR* AssetPath;
			const TCHAR* RelFbx;
			bool bRequireCollision;
			bool bRequireMurimTerrainProfile;
			bool bBotanicalUv1;
		};
		static const FCollisionAndUvSpec Specs[] = {
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01.SM_Tree_Deciduous_01"), TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02.SM_Tree_Deciduous_02"), TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_02.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03.SM_Tree_Deciduous_03"), TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_03.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01.SM_Tree_Pine_01"), TEXT("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_02.SM_Tree_Pine_02"), TEXT("Staging/Meshes/Foliage/SM_Tree_Pine_02.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01.SM_Bamboo_Grove_01"), TEXT("Staging/Meshes/Foliage/SM_Bamboo_Grove_01.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02.SM_Bamboo_Grove_02"), TEXT("Staging/Meshes/Foliage/SM_Bamboo_Grove_02.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01.SM_Tree_Willow_01"), TEXT("Staging/Meshes/Foliage/SM_Tree_Willow_01.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_02.SM_Tree_Willow_02"), TEXT("Staging/Meshes/Foliage/SM_Tree_Willow_02.fbx"), true, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01.SM_Groundcover_Grass_01"), TEXT("Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01"), TEXT("Staging/Meshes/Foliage/SM_Groundcover_ClearingTurf_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01.SM_Groundcover_Wildflower_01"), TEXT("Staging/Meshes/Foliage/SM_Groundcover_Wildflower_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01.SM_Groundcover_Reed_01"), TEXT("Staging/Meshes/Foliage/SM_Groundcover_Reed_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01.SM_Groundcover_Shrub_01"), TEXT("Staging/Meshes/Foliage/SM_Groundcover_Shrub_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_Fern_01.SM_Debris_Fern_01"), TEXT("Staging/Meshes/Debris/SM_Debris_Fern_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01.SM_Aquatic_WaterLily_01"), TEXT("Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01.SM_Aquatic_SubmergedRush_01"), TEXT("Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx"), false, false, true},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01.SM_Rock_Cliff_01"), TEXT("Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02.SM_Rock_Cliff_02"), TEXT("Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01.SM_Rock_Boulder_01"), TEXT("Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02.SM_Rock_Boulder_02"), TEXT("Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01.SM_Rock_Scree_01"), TEXT("Staging/Meshes/Rocks/SM_Rock_Scree_01.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_02.SM_Rock_Scree_02"), TEXT("Staging/Meshes/Rocks/SM_Rock_Scree_02.fbx"), true, true, false},
			{TEXT("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01.SM_Debris_FallenLog_01"), TEXT("Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx"), true, true, false}
		};

		for (const FCollisionAndUvSpec& Spec : Specs)
		{
			const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Spec.AssetPath);
			if (!Mesh)
			{
				continue;
			}
			const UBodySetup* Body = Mesh->GetBodySetup();
			if (Spec.bRequireCollision)
			{
				Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 %s BodySetup valid"), Spec.AssetPath), Body);
				if (Body)
				{
					const int32 TotalElems = Body->AggGeom.GetElementCount();
					Test.TestTrue(
						FString::Printf(TEXT("T-ENG-16 %s custom collision hulls > 0 (got %d)"), Spec.AssetPath, TotalElems),
						TotalElems > 0);
					if (Spec.bRequireMurimTerrainProfile)
					{
						Test.TestEqual(
							FString::Printf(TEXT("T-ENG-16 %s CollisionProfile == MurimTerrain"), Spec.AssetPath),
							Body->DefaultInstance.GetCollisionProfileName(),
							FName(TEXT("MurimTerrain")));
					}
				}
			}

			const FStaticMeshRenderData* Rd = Mesh->GetRenderData();
			if (Spec.bBotanicalUv1 && Rd && Rd->LODResources.Num() > 0)
			{
				const FStaticMeshLODResources& Lod0 = Rd->LODResources[0];
				const uint32 NumUvs = Lod0.VertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords();
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-16 %s LOD0 NumTexCoords >= 2 for UV1 (got %u)"), Spec.AssetPath, NumUvs),
					NumUvs >= 2);
				if (NumUvs >= 2)
				{
					const uint32 NumVerts = Lod0.VertexBuffers.PositionVertexBuffer.GetNumVertices();
					FVector2f UvMin(FLT_MAX, FLT_MAX);
					FVector2f UvMax(-FLT_MAX, -FLT_MAX);
					bool bAllFinite = true;
					for (uint32 V = 0; V < NumVerts; ++V)
					{
						const FVector2f Uv1 = Lod0.VertexBuffers.StaticMeshVertexBuffer.GetVertexUV(V, 1);
						if (!FMath::IsFinite(Uv1.X) || !FMath::IsFinite(Uv1.Y))
						{
							bAllFinite = false;
							break;
						}
						UvMin.X = FMath::Min(UvMin.X, Uv1.X);
						UvMin.Y = FMath::Min(UvMin.Y, Uv1.Y);
						UvMax.X = FMath::Max(UvMax.X, Uv1.X);
						UvMax.Y = FMath::Max(UvMax.Y, Uv1.Y);
					}
					Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s LOD0 UV1 all finite"), Spec.AssetPath), bAllFinite);
					Test.TestTrue(
						FString::Printf(TEXT("T-ENG-16 %s LOD0 UV1 non-degenerate"), Spec.AssetPath),
						(UvMax.X - UvMin.X) > 1e-4f || (UvMax.Y - UvMin.Y) > 1e-4f);
				}
			}

#if WITH_EDITOR
			const FString FullFbxPath = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir(), Spec.RelFbx);
			if (IFileManager::Get().FileExists(*FullFbxPath))
			{
				FMurimFbxManifestT16 Staged;
				const bool bParsed = LoadStagedFbxManifestT16(Spec.RelFbx, Spec.bBotanicalUv1, Staged);
				Test.TestTrue(FString::Printf(TEXT("T-ENG-16 Parsed staged FBX %s"), Spec.RelFbx), bParsed);
				if (bParsed && Spec.bRequireCollision && Body)
				{
					TArray<FMurimFbxHullT16> ActualHulls;
					for (const FKConvexElem& E : Body->AggGeom.ConvexElems)
					{
						ActualHulls.Add({TEXT("UCX"), ComputeBodyElemBoundsT16(TEXT("UCX"), &E)});
					}
					for (const FKSphylElem& E : Body->AggGeom.SphylElems)
					{
						ActualHulls.Add({TEXT("UCP"), ComputeBodyElemBoundsT16(TEXT("UCP"), &E)});
					}
					for (const FKBoxElem& E : Body->AggGeom.BoxElems)
					{
						ActualHulls.Add({TEXT("UBX"), ComputeBodyElemBoundsT16(TEXT("UBX"), &E)});
					}
					for (const FKSphereElem& E : Body->AggGeom.SphereElems)
					{
						ActualHulls.Add({TEXT("USP"), ComputeBodyElemBoundsT16(TEXT("USP"), &E)});
					}
					Test.TestEqual(
						FString::Printf(TEXT("T-ENG-16 %s custom collision count == staged (%d)"), Spec.AssetPath, Staged.Hulls.Num()),
						ActualHulls.Num(),
						Staged.Hulls.Num());
					for (const FMurimFbxHullT16& Exp : Staged.Hulls)
					{
						int32 MatchedIdx = INDEX_NONE;
						for (int32 I = 0; I < ActualHulls.Num(); ++I)
						{
							if (ActualHulls[I].Kind != Exp.Kind)
							{
								continue;
							}
							const FVector ExpSz = Exp.Bounds.GetSize();
							const FVector ActSz = ActualHulls[I].Bounds.GetSize();
							const bool bOkX = ExpSz.X > 0.0 && FMath::Abs(ActualHulls[I].Bounds.Min.X - Exp.Bounds.Min.X) <= 0.02 * ExpSz.X
								&& FMath::Abs(ActualHulls[I].Bounds.Max.X - Exp.Bounds.Max.X) <= 0.02 * ExpSz.X
								&& FMath::Abs(ActSz.X - ExpSz.X) <= 0.02 * ExpSz.X;
							const bool bOkY = ExpSz.Y > 0.0 && FMath::Abs(ActualHulls[I].Bounds.Min.Y - Exp.Bounds.Min.Y) <= 0.02 * ExpSz.Y
								&& FMath::Abs(ActualHulls[I].Bounds.Max.Y - Exp.Bounds.Max.Y) <= 0.02 * ExpSz.Y
								&& FMath::Abs(ActSz.Y - ExpSz.Y) <= 0.02 * ExpSz.Y;
							const bool bOkZ = ExpSz.Z > 0.0 && FMath::Abs(ActualHulls[I].Bounds.Min.Z - Exp.Bounds.Min.Z) <= 0.02 * ExpSz.Z
								&& FMath::Abs(ActualHulls[I].Bounds.Max.Z - Exp.Bounds.Max.Z) <= 0.02 * ExpSz.Z
								&& FMath::Abs(ActSz.Z - ExpSz.Z) <= 0.02 * ExpSz.Z;
							if (bOkX && bOkY && bOkZ)
							{
								MatchedIdx = I;
								break;
							}
						}
						Test.TestTrue(
							FString::Printf(TEXT("T-ENG-16 %s %s hull bounds within 2%% of staged FBX"), Spec.AssetPath, *Exp.Kind),
							MatchedIdx != INDEX_NONE);
						if (MatchedIdx != INDEX_NONE)
						{
							ActualHulls.RemoveAt(MatchedIdx);
						}
					}
				}
				if (bParsed && Spec.bBotanicalUv1 && Rd && Rd->LODResources.Num() > 0)
				{
					const FStaticMeshLODResources& Lod0 = Rd->LODResources[0];
					Test.TestTrue(
						FString::Printf(TEXT("T-ENG-16 %s staged FBX has UV1 corners (%d)"), Spec.RelFbx, Staged.Uv1Corners.Num()),
						Staged.Uv1Corners.Num() > 0);
					if (Staged.Uv1Corners.Num() > 0 && Lod0.VertexBuffers.StaticMeshVertexBuffer.GetNumTexCoords() >= 2)
					{
						TMap<FIntVector, TArray<FMurimFbxUvCornerT16>> StagedLookup;
						FVector2f StagedMin(FLT_MAX, FLT_MAX);
						FVector2f StagedMax(-FLT_MAX, -FLT_MAX);
						for (const FMurimFbxUvCornerT16& Corner : Staged.Uv1Corners)
						{
							StagedMin.X = FMath::Min(StagedMin.X, Corner.Uv.X);
							StagedMin.Y = FMath::Min(StagedMin.Y, Corner.Uv.Y);
							StagedMax.X = FMath::Max(StagedMax.X, Corner.Uv.X);
							StagedMax.Y = FMath::Max(StagedMax.Y, Corner.Uv.Y);
							const FIntVector Key(
								FMath::RoundToInt(Corner.Pos.X),
								FMath::RoundToInt(Corner.Pos.Y),
								FMath::RoundToInt(Corner.Pos.Z));
							StagedLookup.FindOrAdd(Key).Add(Corner);
						}
						const uint32 NumVerts = Lod0.VertexBuffers.PositionVertexBuffer.GetNumVertices();
						FVector2f ImpMin(FLT_MAX, FLT_MAX);
						FVector2f ImpMax(-FLT_MAX, -FLT_MAX);
						int32 MatchedVerts = 0;
						for (uint32 V = 0; V < NumVerts; ++V)
						{
							const FVector3f Pos = Lod0.VertexBuffers.PositionVertexBuffer.VertexPosition(V);
							const FVector2f Uv1 = Lod0.VertexBuffers.StaticMeshVertexBuffer.GetVertexUV(V, 1);
							ImpMin.X = FMath::Min(ImpMin.X, Uv1.X);
							ImpMin.Y = FMath::Min(ImpMin.Y, Uv1.Y);
							ImpMax.X = FMath::Max(ImpMax.X, Uv1.X);
							ImpMax.Y = FMath::Max(ImpMax.Y, Uv1.Y);
							const FIntVector BaseKey(
								FMath::RoundToInt(Pos.X),
								FMath::RoundToInt(Pos.Y),
								FMath::RoundToInt(Pos.Z));
							bool bFound = false;
							for (int32 Dx = -1; Dx <= 1 && !bFound; ++Dx)
							{
								for (int32 Dy = -1; Dy <= 1 && !bFound; ++Dy)
								{
									for (int32 Dz = -1; Dz <= 1 && !bFound; ++Dz)
									{
										if (const TArray<FMurimFbxUvCornerT16>* Bucket = StagedLookup.Find(BaseKey + FIntVector(Dx, Dy, Dz)))
										{
											for (const FMurimFbxUvCornerT16& Cand : *Bucket)
											{
												if (FVector3f::Dist(Pos, Cand.Pos) <= 0.05f && FVector2f::Distance(Uv1, Cand.Uv) <= 5e-3f)
												{
													bFound = true;
													break;
												}
											}
										}
									}
								}
							}
							if (bFound)
							{
								++MatchedVerts;
							}
						}
						Test.TestEqual(
							FString::Printf(TEXT("T-ENG-16 %s all LOD0 vertices UV1 match staged FBX"), Spec.AssetPath),
							MatchedVerts,
							static_cast<int32>(NumVerts));
						Test.TestTrue(
							FString::Printf(TEXT("T-ENG-16 %s UV1 envelope matches staged FBX"), Spec.AssetPath),
							FVector2f::Distance(ImpMin, StagedMin) <= 5e-3f && FVector2f::Distance(ImpMax, StagedMax) <= 5e-3f);
					}
				}
			}
#endif
		}
	}

#if WITH_EDITOR
	void VerifyLandscapeSamplersShared(FAutomationTestBase& Test, const TCHAR* TestTag)
	{
		UMaterial* LandMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimLandscape.M_MurimLandscape"));
		Test.TestNotNull(FString::Printf(TEXT("%s Loaded M_MurimLandscape"), TestTag), LandMat);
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
		Test.TestTrue(FString::Printf(TEXT("%s M_MurimLandscape texture samples >= 18 (got %d)"), TestTag, SampleNodes), SampleNodes >= 18);
		Test.TestTrue(FString::Printf(TEXT("%s M_MurimLandscape uses shared Wrap & Clamp samplers"), TestTag), bWrapShared && bClampShared);
		Test.TestTrue(
			FString::Printf(TEXT("%s M_MurimLandscape authored samplers <= 14 (got %d)"), TestTag, EstimatedSamplers),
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
					FString::Printf(TEXT("%s M_MurimLandscape compiled samplers <= 14 (got %d)"), TestTag, CompiledSamplers),
					CompiledSamplers <= 14);
			}
		}
	}
#endif

	void VerifyPhaseETransitionShadersT16(FAutomationTestBase& Test)
	{
		// 1. LandscapeGrassTypes WPO disable == 8500 cm
		static const TCHAR* const LgtPaths[3] = {
			TEXT("/Game/Environment/Assets/Foliage/LGT_ClearingTurf.LGT_ClearingTurf"),
			TEXT("/Game/Environment/Assets/Foliage/LGT_MeadowGrass.LGT_MeadowGrass"),
			TEXT("/Game/Environment/Assets/Foliage/LGT_WoodlandUnderstory.LGT_WoodlandUnderstory")
		};
		for (const TCHAR* LgtPath : LgtPaths)
		{
			TArray<FMurimLgtVarietyInfo> Varieties;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 Loaded %s"), LgtPath), ReadLgtVarieties(LgtPath, Varieties) && Varieties.Num() > 0);
			for (int32 Idx = 0; Idx < Varieties.Num(); ++Idx)
			{
				Test.TestEqual(
					FString::Printf(TEXT("T-ENG-16 %s variety %d WPO disable == 8500 cm"), LgtPath, Idx),
					Varieties[Idx].WpoDisableDist,
					8500u);
			}
		}

#if WITH_EDITOR
		// 2. M_MurimLandscape: <= 14 samplers + hard-zero non-turf grass at ClearingTurf >= 0.75
		VerifyLandscapeSamplersShared(Test, TEXT("T-ENG-16"));
		if (UMaterial* LandMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimLandscape.M_MurimLandscape")))
		{
			UMaterialExpression* GrassOutExpr = nullptr;
			for (const TObjectPtr<UMaterialExpression>& Expr : LandMat->GetExpressions())
			{
				if (Expr && Expr->GetClass()->GetFName() == FName(TEXT("MaterialExpressionLandscapeGrassOutput")))
				{
					GrassOutExpr = Expr.Get();
					break;
				}
			}
			Test.TestNotNull(TEXT("T-ENG-16 M_MurimLandscape has LandscapeGrassOutput"), GrassOutExpr);
			if (GrassOutExpr)
			{
				TMap<FName, UMaterialExpression*> NamedRoots;
				for (int32 Idx = 0; FExpressionInput* In = GrassOutExpr->GetInput(Idx); ++Idx)
				{
					if (In->Expression)
					{
						NamedRoots.Add(GrassOutExpr->GetInputName(Idx), In->Expression);
					}
				}
				Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects MeadowGrass"), NamedRoots.Contains(FName(TEXT("MeadowGrass"))));
				Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects ClearingTurf"), NamedRoots.Contains(FName(TEXT("ClearingTurf"))));
				Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects WoodlandUnderstory"), NamedRoots.Contains(FName(TEXT("WoodlandUnderstory"))));

				auto TraceClearingGate = [](UMaterialExpression* Root, bool& OutClearingTex, bool& Out075, bool& Out003)
				{
					OutClearingTex = false;
					Out075 = false;
					Out003 = false;
					if (!Root)
					{
						return;
					}
					TArray<UMaterialExpression*> Queue;
					TSet<UMaterialExpression*> Visited;
					Queue.Add(Root);
					Visited.Add(Root);
					while (Queue.Num() > 0)
					{
						UMaterialExpression* Cur = Queue.Pop();
						if (const UMaterialExpressionTextureSample* Ts = Cast<UMaterialExpressionTextureSample>(Cur))
						{
							if (Ts->Texture && Ts->Texture->GetName() == TEXT("T_HomeValley_Mask_ClearingTurf"))
							{
								OutClearingTex = true;
							}
						}
						if (const UMaterialExpressionConstant* C = Cast<UMaterialExpressionConstant>(Cur))
						{
							if (FMath::IsNearlyEqual(C->R, 0.75f, 1e-4f))
							{
								Out075 = true;
							}
							if (FMath::IsNearlyEqual(C->R, 0.03f, 1e-4f))
							{
								Out003 = true;
							}
						}
						for (int32 Idx = 0; FExpressionInput* In = Cur->GetInput(Idx); ++Idx)
						{
							if (In->Expression && !Visited.Contains(In->Expression))
							{
								Visited.Add(In->Expression);
								Queue.Add(In->Expression);
							}
						}
					}
				};
				for (const TCHAR* NonTurfPin : {TEXT("MeadowGrass"), TEXT("WoodlandUnderstory")})
				{
					UMaterialExpression* Root = NamedRoots.FindRef(FName(NonTurfPin));
					bool bTex = false, b075 = false, b003 = false;
					TraceClearingGate(Root, bTex, b075, b003);
					Test.TestTrue(
						FString::Printf(TEXT("T-ENG-16 M_MurimLandscape %s hard-zeroed by ClearingTurf >= 0.75 gate"), NonTurfPin),
						bTex && b075 && b003);
				}
			}
		}

		// 3. M_MurimGrass: smooth 6200-8200 cm distance snow handoff (zero 85 m burial pop)
		if (UMaterial* GrassMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimGrass.M_MurimGrass")))
		{
			const UMaterialExpressionCustom* WinterHandoff = nullptr;
			for (const TObjectPtr<UMaterialExpression>& Expr : GrassMat->GetExpressions())
			{
				const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(Expr.Get());
				if (Custom && Custom->Description == TEXT("Winter handoff"))
				{
					WinterHandoff = Custom;
					break;
				}
			}
			Test.TestNotNull(TEXT("T-ENG-16 M_MurimGrass has Winter handoff custom taper"), WinterHandoff);
			if (WinterHandoff)
			{
				Test.TestTrue(
					TEXT("T-ENG-16 M_MurimGrass Winter handoff smoothstep(6200, 8200) without 15500/24000 dead sink"),
					WinterHandoff->Code.Contains(TEXT("smoothstep"))
						&& WinterHandoff->Code.Contains(TEXT("6200.0"))
						&& WinterHandoff->Code.Contains(TEXT("8200.0"))
						&& !WinterHandoff->Code.Contains(TEXT("15500"))
						&& !WinterHandoff->Code.Contains(TEXT("24000")));
			}
		}

		// 4. M_MurimWater: B >= 0.30 calm-pool deadzone
		if (UMaterial* WaterMat = LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimWater.M_MurimWater")))
		{
			bool bFlowMap = false;
			bool bDeadzone030 = false;
			bool bRampScale = false;
			for (const TObjectPtr<UMaterialExpression>& Expr : WaterMat->GetExpressions())
			{
				if (const UMaterialExpressionTextureSample* Ts = Cast<UMaterialExpressionTextureSample>(Expr.Get()))
				{
					if (Ts->Texture && Ts->Texture->GetName() == TEXT("T_Water_FlowMap"))
					{
						bFlowMap = true;
					}
				}
				if (const UMaterialExpressionConstant* C = Cast<UMaterialExpressionConstant>(Expr.Get()))
				{
					if (FMath::IsNearlyEqual(C->R, 0.30f, 1e-4f))
					{
						bDeadzone030 = true;
					}
					if (FMath::IsNearlyEqual(C->R, 4.0f, 1e-4f))
					{
						bRampScale = true;
					}
				}
			}
			Test.TestTrue(
				TEXT("T-ENG-16 M_MurimWater encodes T_Water_FlowMap B >= 0.30 calm-pool deadzone"),
				bFlowMap && bDeadzone030 && bRampScale);
		}

		// 5. MF_MurimWeatherSurface: frac() + (Nx, Ny) inverse-quadrant rotated puddle ripples
		UMaterialFunction* WeatherFn = LoadObject<UMaterialFunction>(nullptr, TEXT("/Game/Core/MF_MurimWeatherSurface.MF_MurimWeatherSurface"));
		Test.TestNotNull(TEXT("T-ENG-16 Loaded MF_MurimWeatherSurface"), WeatherFn);
		if (WeatherFn)
		{
			const UMaterialExpressionCustom* PuddleCell = nullptr;
			const UMaterialExpressionCustom* InverseQuadrant = nullptr;
			bool bTile68 = false;
			bool bTile113 = false;
			for (const TObjectPtr<UMaterialExpression>& Expr : WeatherFn->GetExpressions())
			{
				if (const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(Expr.Get()))
				{
					if (Custom->Description == TEXT("Puddle cell"))
					{
						PuddleCell = Custom;
					}
					else if (Custom->Description == TEXT("Inverse quadrant"))
					{
						InverseQuadrant = Custom;
					}
				}
				if (const UMaterialExpressionConstant* C = Cast<UMaterialExpressionConstant>(Expr.Get()))
				{
					if (FMath::IsNearlyEqual(C->R, 68.0f, 1e-3f)) { bTile68 = true; }
					if (FMath::IsNearlyEqual(C->R, 113.0f, 1e-3f)) { bTile113 = true; }
				}
			}
			Test.TestNotNull(TEXT("T-ENG-16 MF_MurimWeatherSurface has Puddle cell custom node"), PuddleCell);
			Test.TestNotNull(TEXT("T-ENG-16 MF_MurimWeatherSurface has Inverse quadrant custom node"), InverseQuadrant);
			if (PuddleCell)
			{
				Test.TestTrue(
					TEXT("T-ENG-16 MF_MurimWeatherSurface Puddle cell wraps UV via frac(grid) & frac(WindTime)"),
					PuddleCell->Code.Contains(TEXT("frac(grid)")) && PuddleCell->Code.Contains(TEXT("frac(WindTime")) && bTile68 && bTile113);
			}
			if (InverseQuadrant)
			{
				Test.TestTrue(
					TEXT("T-ENG-16 MF_MurimWeatherSurface counter-rotates tangent (Nx, Ny) by quadrant"),
					InverseQuadrant->Code.Contains(TEXT("CellData.zw")) && InverseQuadrant->Code.Contains(TEXT("N.xy")));
			}
		}
#endif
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
	FHitResult TerrainHit;
	const bool bTerrainHit = Refs.World->LineTraceSingleByChannel(
		TerrainHit,
		FVector(-15000.0, 0.0, 20000.0),
		FVector(-15000.0, 0.0, -5000.0),
		ECC_MurimTerrain);
	TestTrue(TEXT("T-ENG-12 L_HomeValley terrain blocks ECC_MurimTerrain at Home"), bTerrainHit);
	UMurimUIStyleHelper* Helper = Refs.UI->GetStyleHelper();
	TestTrue(TEXT("T-ENG-12 UIThemeConfig.json loaded from disk"), Helper && Helper->DidLoadFromDisk());

	// Spawn an AMurimDoorActor to verify stateless door reset across ReturnToTitle -> Start
	FActorSpawnParameters DoorSpawnParams;
	DoorSpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimDoorActor* TestDoor = Refs.World->SpawnActor<AMurimDoorActor>(
		AMurimDoorActor::StaticClass(),
		FVector(-17200.0, -1400.0, 390.0),
		FRotator::ZeroRotator,
		DoorSpawnParams);
	if (TestDoor)
	{
		FMurimDoorInstanceSpec Spec;
		Spec.DoorId = TEXT("T12_TestDoor");
		Spec.BuildingId = TEXT("T12_Bldg");
		Spec.Variant = EMurimDoorVariant::SingleHinged;
		Spec.LocationCm = FVector(-17200.0, -1400.0, 390.0);
		TestDoor->InitializeFromSpec(Spec);
	}
	TestNotNull(TEXT("T-ENG-12 Test AMurimDoorActor spawned"), TestDoor);

	// 1. Launch -> Title Screen (overlay + drift + HUD hidden + clock inactive)
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 Launch"));

	// 2. Click Start -> fresh Year 1 Spring Day 1 08:00 Clear Twin-Ford spawn, doors closed
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	VerifyFreshSessionState(*this, Refs, TEXT("T-ENG-12 Start1"));

	// 3. Open doors + step speed + Pass Time (+1 Day) + F10 HUD hide
	MutateCitySessionStateT12(*this, Refs, TestDoor);

	// 4. Esc -> Return to Title (immediate Title restore, HUD hidden, clock inactive)
	Refs.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-12 Esc opens PauseMenu before ReturnToTitle"), static_cast<uint8>(Refs.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	Refs.UI->GetPauseMenuWidget()->ClickReturnToTitle();
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 ReturnToTitle"));

	// 5. Second Start -> fresh Year 1 Spring Day 1 08:00 Clear Twin-Ford reset, all doors Closed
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
	VerifyNaniteMeshesT17(*this, Refs.World);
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

// T-ENG-16: v0.1.6 restaged PBR, custom collision/UV1 parity, Phase E transition shaders & multi-slot audit.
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
	VerifyCustomCollisionAndUv1ParityT16(*this);
	VerifyPhaseETransitionShadersT16(*this);
	VerifyMultiSlotBindingHelperT16(*this);
	VerifyPreservedUiAssetsT15(*this, Refs);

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

		float SampleMaskBilinear(double FxCol, double FyRow) const
		{
			const double Cx = FMath::Clamp(FxCol, 0.0, static_cast<double>(Res - 1));
			const double Cy = FMath::Clamp(FyRow, 0.0, static_cast<double>(Res - 1));
			const int32 X0 = FMath::Min(Res - 2, static_cast<int32>(Cx));
			const int32 Y0 = FMath::Min(Res - 2, static_cast<int32>(Cy));
			const float Tx = static_cast<float>(Cx - X0);
			const float Ty = static_cast<float>(Cy - Y0);
			const float Top = FMath::Lerp(ReadNormPixel(X0, Y0), ReadNormPixel(X0 + 1, Y0), Tx);
			const float Bot = FMath::Lerp(ReadNormPixel(X0, Y0 + 1), ReadNormPixel(X0 + 1, Y0 + 1), Tx);
			return FMath::Lerp(Top, Bot, Ty);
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

	struct FMurimPcgVolumeMapT19
	{
		APCGVolume* Aquatic = nullptr;
		APCGVolume* Deciduous = nullptr;
		APCGVolume* Groundcover = nullptr;
	};

	int32 CountPcgVolumeInstancesT19(
		const APCGVolume* Volume,
		FTransform* OutFirstInstanceXf = nullptr,
		const FBox* FilterBox = nullptr)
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
			for (int32 Idx = 0; Idx < Count; ++Idx)
			{
				FTransform Xf;
				Ism->GetInstanceTransform(Idx, Xf, true);
				if (FilterBox && !FilterBox->IsInsideXY(Xf.GetLocation()))
				{
					continue;
				}
				if (OutFirstInstanceXf && TotalInstances == 0)
				{
					*OutFirstInstanceXf = Xf;
				}
				++TotalInstances;
			}
		}
		return TotalInstances;
	}

	bool FindPcgInstanceByClearingMaskT19(
		const APCGVolume* Volume,
		const FMurimTerrainGridT20& ClearingMask,
		float MinCt,
		float MaxCt,
		FVector& OutLoc)
	{
		if (!Volume)
		{
			return false;
		}
		TArray<UInstancedStaticMeshComponent*> IsmComps;
		Volume->GetComponents(IsmComps);
		for (const UInstancedStaticMeshComponent* Ism : IsmComps)
		{
			if (!Ism || !Ism->GetStaticMesh())
			{
				continue;
			}
			for (int32 Idx = 0; Idx < Ism->GetInstanceCount(); ++Idx)
			{
				FTransform Xf;
				Ism->GetInstanceTransform(Idx, Xf, true);
				const FVector Loc = Xf.GetLocation();
				const float Ct = ClearingMask.SampleMask(Loc.X, Loc.Y);
				if (Ct >= MinCt && Ct < MaxCt)
				{
					OutLoc = Loc;
					return true;
				}
			}
		}
		return false;
	}

	FMurimPcgVolumeMapT19 VerifyLivePcgVolumesT19(FAutomationTestBase& Test, UWorld* World)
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
		FMurimPcgVolumeMapT19 Result;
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
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-19 %s (%s) bActivated == false at runtime"), *Vol->GetName(), *GraphName),
				static_cast<bool>(Vol->PCGComponent->bActivated));
			const int32 Instances = CountPcgVolumeInstancesT19(Vol);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-19 %s (%s) serialized instances > 0 (got %d)"), *Vol->GetName(), *GraphName, Instances),
				Instances > 0);
			if (GraphName == TEXT("PCG_AquaticFlora")) { Result.Aquatic = Vol; }
			else if (GraphName == TEXT("PCG_ValleyDeciduous")) { Result.Deciduous = Vol; }
			else if (GraphName == TEXT("PCG_ValleyGroundcover")) { Result.Groundcover = Vol; }
		}
		Test.TestEqual(TEXT("T-ENG-19 Exactly 8 APCGVolume actors in L_HomeValley"), VolumeCount, 8);
		Test.TestEqual(TEXT("T-ENG-19 All 8 PCGGraph volumes matched"), MatchedGraphs.Num(), 8);
		return Result;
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

	void VerifyClearingExcludeScenarioT19(
		FAutomationTestBase& Test,
		UWorld* World,
		APCGVolume* TargetVol,
		const TCHAR* ScenarioLabel,
		const FVector& ExcludeCenter,
		const FVector& ExcludeExtent)
	{
		UPCGSubsystem* PcgSub = UPCGSubsystem::GetInstance(World);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-19 [%s] UPCGSubsystem active"), ScenarioLabel), PcgSub);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-19 [%s] Target APCGVolume valid"), ScenarioLabel), TargetVol);
		if (!PcgSub || !TargetVol || !TargetVol->PCGComponent)
		{
			return;
		}

		UPCGComponent* PcgComp = TargetVol->PCGComponent;
		const bool bPrevActivated = PcgComp->bActivated;

		// Ensure baseline instances are populated on TargetVol even if a prior scenario's MurimClearingExclude
		// actor invalidated inactive sibling PCGComponents during World->Tick.
		if (CountPcgVolumeInstancesT19(TargetVol) == 0)
		{
			PcgSub->FlushCache();
			PcgComp->bActivated = true;
			PcgComp->GenerateLocal(true);
			WaitForPcgCompletionT19(World, PcgSub, PcgComp);
		}

		const FBox ExcludeBounds(ExcludeCenter - ExcludeExtent, ExcludeCenter + ExcludeExtent);
		const int32 BeforeCount = CountPcgVolumeInstancesT19(TargetVol);
		const int32 BeforeInside = CountPcgVolumeInstancesT19(TargetVol, nullptr, &ExcludeBounds);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-19 [%s] instances inside exclude box before > 0 (got %d)"), ScenarioLabel, BeforeInside),
			BeforeInside > 0);

		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* ExcludeActor = World->SpawnActor<AActor>(AActor::StaticClass(), ExcludeCenter, FRotator::ZeroRotator, SpawnParams);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-19 [%s] Spawned MurimClearingExclude actor"), ScenarioLabel), ExcludeActor);
		if (!ExcludeActor)
		{
			PcgComp->bActivated = bPrevActivated;
			return;
		}

		UBoxComponent* ExcludeBox = NewObject<UBoxComponent>(ExcludeActor, TEXT("ExcludeBox"));
		ExcludeBox->SetBoxExtent(ExcludeExtent);
		ExcludeBox->SetCollisionProfileName(TEXT("NoCollision"));
		ExcludeBox->SetWorldLocation(ExcludeCenter);
		ExcludeActor->SetRootComponent(ExcludeBox);
		ExcludeActor->AddInstanceComponent(ExcludeBox);
		ExcludeBox->RegisterComponent();
		ExcludeActor->Tags.Add(FName(TEXT("MurimClearingExclude")));

		PcgSub->FlushCache();
		PcgComp->bActivated = true;
		PcgComp->GenerateLocal(true);
		WaitForPcgCompletionT19(World, PcgSub, PcgComp);

		const int32 AfterCount = CountPcgVolumeInstancesT19(TargetVol);
		const int32 AfterInside = CountPcgVolumeInstancesT19(TargetVol, nullptr, &ExcludeBounds);
		Test.TestTrue(
			FString::Printf(TEXT("T-ENG-19 [%s] MurimClearingExclude subtracted instances (%d -> %d)"), ScenarioLabel, BeforeCount, AfterCount),
			AfterCount < BeforeCount);
		Test.TestEqual(
			FString::Printf(TEXT("T-ENG-19 [%s] 0 instances inside MurimClearingExclude box"), ScenarioLabel),
			AfterInside,
			0);

		ExcludeActor->Destroy();
		PcgSub->FlushCache();
		PcgComp->GenerateLocal(true);
		WaitForPcgCompletionT19(World, PcgSub, PcgComp);
		PcgComp->bActivated = bPrevActivated;
	}

	void VerifyClearingExcludeDifferenceT19(
		FAutomationTestBase& Test,
		UWorld* World,
		const FMurimPcgVolumeMapT19& Volumes)
	{
		const FVector Extent(5000.0, 5000.0, 5000.0);

		// Locate all target locations BEFORE spawning any MurimClearingExclude actor (which dirties sibling graphs)
		FTransform AquaticSample = FTransform::Identity;
		const int32 AquaticCount = CountPcgVolumeInstancesT19(Volumes.Aquatic, &AquaticSample);
		Test.TestTrue(TEXT("T-ENG-19 AquaticFlora has instances"), AquaticCount > 0);

		FMurimTerrainGridT20 ClearingMask;
		Test.TestTrue(
			TEXT("T-ENG-19 Loaded T_HomeValley_Mask_ClearingTurf"),
			ClearingMask.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf.T_HomeValley_Mask_ClearingTurf")));

		FVector DryTreeLoc = FVector::ZeroVector;
		const bool bFoundDryTree = FindPcgInstanceByClearingMaskT19(Volumes.Deciduous, ClearingMask, 0.0f, 0.12f, DryTreeLoc);
		Test.TestTrue(TEXT("T-ENG-19 Located dry woodland instance in PCG_ValleyDeciduous"), bFoundDryTree);

		FVector DryGroundLoc = FVector::ZeroVector;
		const bool bFoundDryGround = FindPcgInstanceByClearingMaskT19(Volumes.Groundcover, ClearingMask, 0.0f, 0.12f, DryGroundLoc);
		Test.TestTrue(TEXT("T-ENG-19 Located dry woodland instance in PCG_ValleyGroundcover"), bFoundDryGround);

		FVector PadEdgeLoc = FVector::ZeroVector;
		const bool bFoundPadEdge = FindPcgInstanceByClearingMaskT19(Volumes.Groundcover, ClearingMask, 0.12f, 0.72f, PadEdgeLoc);
		Test.TestTrue(TEXT("T-ENG-19 Located clearing-pad-edge instance in PCG_ValleyGroundcover"), bFoundPadEdge);

		// (a) PCG_AquaticFlora
		if (AquaticCount > 0)
		{
			VerifyClearingExcludeScenarioT19(Test, World, Volumes.Aquatic, TEXT("AquaticFlora"), AquaticSample.GetLocation(), Extent);
		}
		// (b) Dry woodland grove (PCG_ValleyDeciduous + PCG_ValleyGroundcover)
		if (bFoundDryTree)
		{
			VerifyClearingExcludeScenarioT19(Test, World, Volumes.Deciduous, TEXT("DryWoodlandDeciduous"), DryTreeLoc, Extent);
		}
		if (bFoundDryGround)
		{
			VerifyClearingExcludeScenarioT19(Test, World, Volumes.Groundcover, TEXT("DryWoodlandGroundcover"), DryGroundLoc, Extent);
		}
		// (c) Across a clearing pad edge (0.12 <= ct < 0.72)
		if (bFoundPadEdge)
		{
			VerifyClearingExcludeScenarioT19(Test, World, Volumes.Groundcover, TEXT("ClearingPadEdge"), PadEdgeLoc, Extent);
		}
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

	const FMurimPcgVolumeMapT19 Volumes = VerifyLivePcgVolumesT19(*this, Refs.World);
	VerifyClearingExcludeDifferenceT19(*this, Refs.World, Volumes);
	VerifySubstrateNaniteAndOpaqueGrassT19(*this);
	VerifyScalabilityPresetTransitionsT19(*this);

	return !HasAnyErrors();
}

namespace
{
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
		VerifyLandscapeSamplersShared(Test, TEXT("T-ENG-20"));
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

	void VerifyStreamBankConsolidationAndRockBudgetT20(FAutomationTestBase& Test, UWorld* World)
	{
		static const TCHAR* const ExpectedBankTags[4] = {
			TEXT("ISM_StreamBankRocks_Boulder01"),
			TEXT("ISM_StreamBankRocks_Boulder02"),
			TEXT("ISM_StreamBankRocks_Scree01"),
			TEXT("ISM_StreamBankRocks_Scree02")
		};
		int32 LegacyCutBankCount = 0;
		int32 TotalBankRocks = 0;
		int32 TotalPcgRocks = 0;
		int32 TotalPlacedRocks = 0;
		TSet<FString> MatchedBankActors;

		auto IsRockMesh = [](const UStaticMesh* Sm) -> bool
		{
			if (!Sm)
			{
				return false;
			}
			const FString Name = Sm->GetName();
			return Name.StartsWith(TEXT("SM_Rock_Cliff_"))
				|| Name.StartsWith(TEXT("SM_Rock_Boulder_"))
				|| Name.StartsWith(TEXT("SM_Rock_Scree_"));
		};

		for (TActorIterator<AActor> It(World); It; ++It)
		{
			const AActor* Actor = *It;
			if (!Actor)
			{
				continue;
			}
			bool bIsLegacy = Actor->GetName().StartsWith(TEXT("SM_PT08CutBank_"));
			for (const FName& Tag : Actor->Tags)
			{
				if (Tag.ToString().StartsWith(TEXT("SM_PT08CutBank_")))
				{
					bIsLegacy = true;
				}
			}
#if WITH_EDITOR
			if (Actor->GetActorLabel().StartsWith(TEXT("SM_PT08CutBank_")))
			{
				bIsLegacy = true;
			}
#endif
			if (bIsLegacy)
			{
				++LegacyCutBankCount;
			}

			FString BankKey;
			for (const TCHAR* ExpectedTag : ExpectedBankTags)
			{
				if (Actor->ActorHasTag(FName(ExpectedTag)))
				{
					BankKey = ExpectedTag;
					break;
				}
#if WITH_EDITOR
				if (Actor->GetActorLabel() == ExpectedTag)
				{
					BankKey = ExpectedTag;
					break;
				}
#endif
			}
			if (!BankKey.IsEmpty())
			{
				TArray<UInstancedStaticMeshComponent*> IsmComps;
				Actor->GetComponents(IsmComps);
				int32 ActorInsts = 0;
				for (const UInstancedStaticMeshComponent* Ism : IsmComps)
				{
					if (Ism && IsRockMesh(Ism->GetStaticMesh()))
					{
						ActorInsts += Ism->GetInstanceCount();
					}
				}
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-20 Consolidated %s instance count > 0 (got %d)"), *BankKey, ActorInsts),
					ActorInsts > 0);
				TotalBankRocks += ActorInsts;
				MatchedBankActors.Add(BankKey);
				continue;
			}

			if (const APCGVolume* PcgVol = Cast<APCGVolume>(Actor))
			{
				TArray<UInstancedStaticMeshComponent*> IsmComps;
				PcgVol->GetComponents(IsmComps);
				for (const UInstancedStaticMeshComponent* Ism : IsmComps)
				{
					if (Ism && IsRockMesh(Ism->GetStaticMesh()))
					{
						TotalPcgRocks += Ism->GetInstanceCount();
					}
				}
			}
			else if (const AStaticMeshActor* SmActor = Cast<AStaticMeshActor>(Actor))
			{
				const UStaticMeshComponent* Mc = SmActor->GetStaticMeshComponent();
				if (Mc && IsRockMesh(Mc->GetStaticMesh()))
				{
					++TotalPlacedRocks;
				}
			}
		}

		const int32 TotalNaniteRocks = TotalPcgRocks + TotalPlacedRocks + TotalBankRocks;
		Test.TestEqual(TEXT("T-ENG-20 Zero legacy SM_PT08CutBank_* actors"), LegacyCutBankCount, 0);
		Test.TestEqual(TEXT("T-ENG-20 All 4 consolidated ISM_StreamBankRocks_* actors present"), MatchedBankActors.Num(), 4);
		Test.TestTrue(
			FString::Printf(
				TEXT("T-ENG-20 Total Nanite rocks in (0, 1800] (total=%d, pcg=%d, placed=%d, bank=%d)"),
				TotalNaniteRocks, TotalPcgRocks, TotalPlacedRocks, TotalBankRocks),
			TotalNaniteRocks > 0 && TotalNaniteRocks <= 1800);
	}
}

// T-ENG-20: v0.1.6 full-span fluvial endpoints, NE springhead grotto, southern gorge occlusion, consolidated banks, rock budget & clearing audit.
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
	VerifyStreamBankConsolidationAndRockBudgetT20(*this, Refs.World);
#if !UE_BUILD_SHIPPING
	VerifySummerNoonSunAndShadersT20(*this, Refs);
#endif
	VerifyClearingCoreAndFringeT20(*this, Refs.World, ClearingGrid);

	return !HasAnyErrors();
}

namespace
{
	struct FMurimClearingPadDescT21
	{
		FString Id;
		double CenterXM = 0.0;
		double CenterYM = 0.0;
		double RadiusXM = 1.0;
		double RadiusYM = 1.0;
		double RotationDeg = 0.0;
		double TargetElevationM = 0.0;
		double MinWaterSetbackM = 0.0;
	};

	bool EvaluateClearingTurfHeightT21(const FBox& LocalBounds, float ScaleZ, double& OutTransformedHeightCm)
	{
		const double SpanZ = LocalBounds.Max.Z - LocalBounds.Min.Z;
		OutTransformedHeightCm = SpanZ * static_cast<double>(ScaleZ);
		return ScaleZ <= 1.0f + 1e-4f && OutTransformedHeightCm > 0.0 && OutTransformedHeightCm <= 24.0 + 1e-3;
	}

	bool LoadClearingPadsFromValleyBoundsT21(FAutomationTestBase& Test, TArray<FMurimClearingPadDescT21>& OutPads)
	{
		OutPads.Reset();
		const FString JsonPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("ValleyBounds.json"));
		FString JsonText;
		if (!FFileHelper::LoadFileToString(JsonText, *JsonPath))
		{
			Test.AddError(FString::Printf(TEXT("T-ENG-21 Failed to load %s"), *JsonPath));
			return false;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonText);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			Test.AddError(TEXT("T-ENG-21 Failed to parse ValleyBounds.json"));
			return false;
		}
		const TArray<TSharedPtr<FJsonValue>>* PadsArr = nullptr;
		if (!Root->TryGetArrayField(TEXT("clearingPads"), PadsArr) || !PadsArr)
		{
			Test.AddError(TEXT("T-ENG-21 ValleyBounds.json missing clearingPads[]"));
			return false;
		}
		for (const TSharedPtr<FJsonValue>& Val : *PadsArr)
		{
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			if (!Val.IsValid() || !Val->TryGetObject(Obj) || !Obj || !(*Obj).IsValid())
			{
				continue;
			}
			FMurimClearingPadDescT21 Pad;
			(*Obj)->TryGetStringField(TEXT("id"), Pad.Id);
			(*Obj)->TryGetNumberField(TEXT("centerXM"), Pad.CenterXM);
			(*Obj)->TryGetNumberField(TEXT("centerYM"), Pad.CenterYM);
			(*Obj)->TryGetNumberField(TEXT("radiusXM"), Pad.RadiusXM);
			(*Obj)->TryGetNumberField(TEXT("radiusYM"), Pad.RadiusYM);
			(*Obj)->TryGetNumberField(TEXT("rotationDeg"), Pad.RotationDeg);
			(*Obj)->TryGetNumberField(TEXT("targetElevationM"), Pad.TargetElevationM);
			(*Obj)->TryGetNumberField(TEXT("minWaterSetbackM"), Pad.MinWaterSetbackM);
			OutPads.Add(MoveTemp(Pad));
		}
		Test.TestEqual(TEXT("T-ENG-21 ValleyBounds.json defines exactly 4 clearingPads"), OutPads.Num(), 4);
		for (const FMurimClearingPadDescT21& Pad : OutPads)
		{
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-21 Pad %s minWaterSetbackM >= 18.0 (got %.1f)"), *Pad.Id, Pad.MinWaterSetbackM),
				Pad.MinWaterSetbackM >= 18.0);
		}
		return OutPads.Num() == 4;
	}

	double ComputePadRadiusNormT21(double WorldXM, double WorldYM, const FMurimClearingPadDescT21& Pad)
	{
		const double AngleRad = FMath::DegreesToRadians(Pad.RotationDeg);
		const double C = FMath::Cos(AngleRad);
		const double S = FMath::Sin(AngleRad);
		const double Dx = WorldXM - Pad.CenterXM;
		const double Dy = WorldYM - Pad.CenterYM;
		const double Rx = (Dx * C - Dy * S) / FMath::Max(1.0, Pad.RadiusXM);
		const double Ry = (Dx * S + Dy * C) / FMath::Max(1.0, Pad.RadiusYM);
		return FMath::Sqrt(Rx * Rx + Ry * Ry);
	}

	double ComputeEcoclineProbT21(double Ct)
	{
		const double U = FMath::Clamp((Ct - 0.12) / (0.72 - 0.12), 0.0, 1.0);
		const double S = U * U * (3.0 - 2.0 * U);
		const double OneMinusS = 1.0 - S;
		return OneMinusS * OneMinusS;
	}

	double ComputePropFootprintCmT21(const UStaticMesh* Mesh, const FTransform& Xf)
	{
		if (!Mesh)
		{
			return 0.0;
		}
		const FString Name = Mesh->GetName();
		const FVector Scale3D = Xf.GetScale3D();
		const double MaxXyScale = FMath::Max(FMath::Abs(Scale3D.X), FMath::Abs(Scale3D.Y));
		if (Name.StartsWith(TEXT("SM_Tree_")) || Name.StartsWith(TEXT("SM_Bamboo_")))
		{
			double TrunkLocalRadiusCm = 0.0;
			if (const UBodySetup* Body = Mesh->GetBodySetup())
			{
				for (const FKSphylElem& Sphyl : Body->AggGeom.SphylElems)
				{
					const double Radial = static_cast<double>(Sphyl.Radius)
						+ FMath::Sqrt(Sphyl.Center.X * Sphyl.Center.X + Sphyl.Center.Y * Sphyl.Center.Y);
					TrunkLocalRadiusCm = FMath::Max(TrunkLocalRadiusCm, Radial);
				}
				for (const FKConvexElem& Convex : Body->AggGeom.ConvexElems)
				{
					double MaxX = 0.0;
					double MaxY = 0.0;
					for (const FVector& V : Convex.VertexData)
					{
						MaxX = FMath::Max(MaxX, FMath::Abs(V.X));
						MaxY = FMath::Max(MaxY, FMath::Abs(V.Y));
					}
					TrunkLocalRadiusCm = FMath::Max(TrunkLocalRadiusCm, FMath::Sqrt(MaxX * MaxX + MaxY * MaxY));
				}
			}
			return FMath::Max(65.0, TrunkLocalRadiusCm * MaxXyScale);
		}
		const FBox LocalBox = Mesh->GetBoundingBox();
		const double MaxX = FMath::Max(FMath::Abs(LocalBox.Min.X), FMath::Abs(LocalBox.Max.X));
		const double MaxY = FMath::Max(FMath::Abs(LocalBox.Min.Y), FMath::Abs(LocalBox.Max.Y));
		return FMath::Sqrt(MaxX * MaxX + MaxY * MaxY) * MaxXyScale;
	}

	void VerifyClearingTurfAndNegativeFixtureT21(
		FAutomationTestBase& Test,
		UWorld* World,
		const FMurimTerrainGridT20& ClearingMask)
	{
		TArray<FMurimLgtVarietyInfo> Varieties;
		const bool bLoadedLgt = ReadLgtVarieties(
			TEXT("/Game/Environment/Assets/Foliage/LGT_ClearingTurf.LGT_ClearingTurf"),
			Varieties);
		Test.TestTrue(TEXT("T-ENG-21 Loaded LGT_ClearingTurf"), bLoadedLgt);
		Test.TestEqual(TEXT("T-ENG-21 LGT_ClearingTurf strictly 1 GrassVariety"), Varieties.Num(), 1);
		if (Varieties.Num() == 1)
		{
			const FMurimLgtVarietyInfo& V = Varieties[0];
			Test.TestTrue(
				TEXT("T-ENG-21 LGT_ClearingTurf variety mesh == SM_Groundcover_ClearingTurf_01"),
				V.Mesh && V.Mesh->GetName() == TEXT("SM_Groundcover_ClearingTurf_01"));
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-21 LGT_ClearingTurf GrassDensity == 104.0 (got %.2f)"), V.Density),
				FMath::IsNearlyEqual(V.Density, 104.0f, 0.01f));
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-21 LGT_ClearingTurf ScaleZ in [0.72, 1.00] (got [%.2f, %.2f])"), V.ScaleZMin, V.ScaleZMax),
				FMath::IsNearlyEqual(V.ScaleZMin, 0.72f, 1e-3f) && V.ScaleZMax <= 1.0f + 1e-4f);
			Test.TestEqual(TEXT("T-ENG-21 LGT_ClearingTurf StartCull == 18000"), V.StartCull, 18000);
			Test.TestEqual(TEXT("T-ENG-21 LGT_ClearingTurf EndCull == 23500"), V.EndCull, 23500);
			Test.TestEqual(TEXT("T-ENG-21 LGT_ClearingTurf WPO disable == 8500"), V.WpoDisableDist, 8500u);
			Test.TestFalse(TEXT("T-ENG-21 LGT_ClearingTurf bCastDynamicShadow == false"), V.bCastDynamicShadow);
			Test.TestFalse(TEXT("T-ENG-21 LGT_ClearingTurf bReceivesDecals == false"), V.bReceivesDecals);

			if (V.Mesh)
			{
				double MaxHeightCm = 0.0;
				const bool bValid = EvaluateClearingTurfHeightT21(V.Mesh->GetBoundingBox(), V.ScaleZMax, MaxHeightCm);
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-21 LGT_ClearingTurf transformed Z height <= 24.0 cm (got %.3f)"), MaxHeightCm),
					bValid);
			}
		}

		// Audit any generated Landscape Grass HISMs on ALandscape / ALandscapeStreamingProxy
		int32 AuditedHismComps = 0;
		int32 AuditedHismCoreInstances = 0;
		int32 HismTallGrassViolations = 0;
		int32 HismHeightViolations = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			const AActor* Actor = *It;
			if (!Actor)
			{
				continue;
			}
			const FName ClsName = Actor->GetClass()->GetFName();
			if (ClsName != FName(TEXT("Landscape")) && ClsName != FName(TEXT("LandscapeStreamingProxy")))
			{
				continue;
			}
			TArray<UHierarchicalInstancedStaticMeshComponent*> HismComps;
			Actor->GetComponents(HismComps);
			for (const UHierarchicalInstancedStaticMeshComponent* Hism : HismComps)
			{
				const UStaticMesh* Sm = Hism ? Hism->GetStaticMesh() : nullptr;
				if (!Sm)
				{
					continue;
				}
				++AuditedHismComps;
				const FBox LocalBounds = Sm->GetBoundingBox();
				const bool bIsShortTurf = (Sm->GetName() == TEXT("SM_Groundcover_ClearingTurf_01"));
				for (int32 I = 0; I < Hism->GetInstanceCount(); ++I)
				{
					FTransform Xf;
					Hism->GetInstanceTransform(I, Xf, true);
					const float Ct = ClearingMask.SampleMask(Xf.GetLocation().X, Xf.GetLocation().Y);
					if (Ct < 0.75f)
					{
						continue;
					}
					++AuditedHismCoreInstances;
					if (!bIsShortTurf)
					{
						++HismTallGrassViolations;
					}
					double InstH = 0.0;
					if (!EvaluateClearingTurfHeightT21(LocalBounds, static_cast<float>(Xf.GetScale3D().Z), InstH))
					{
						++HismHeightViolations;
					}
				}
			}
		}
		Test.TestEqual(TEXT("T-ENG-21 Landscape Grass HISM 0 non-turf grass in ClearingTurf >= 0.75"), HismTallGrassViolations, 0);
		Test.TestEqual(TEXT("T-ENG-21 Landscape Grass HISM 0 oversized (> 24 cm) turf in core"), HismHeightViolations, 0);
		Test.AddInfo(FString::Printf(
			TEXT("T-ENG-21 Landscape Grass HISM audit: comps=%d, core_instances=%d (nullrhi=%s)"),
			AuditedHismComps, AuditedHismCoreInstances, FApp::CanEverRender() ? TEXT("false") : TEXT("true")));

		// Negative fixture: oversized synthetic tuft (> 24.0 cm) MUST fail the exact same height validator
		UStaticMesh* SyntheticOversizedMesh = NewObject<UStaticMesh>(GetTransientPackage());
		FBoxSphereBounds OversizedBounds(FBox(FVector(-12.0, -12.0, 0.0), FVector(12.0, 12.0, 32.0)));
		SyntheticOversizedMesh->SetExtendedBounds(OversizedBounds);
		double SyntheticHeightCm = 0.0;
		const bool bSyntheticPassed = EvaluateClearingTurfHeightT21(
			SyntheticOversizedMesh->GetExtendedBounds().GetBox(), 1.0f, SyntheticHeightCm);
		Test.TestFalse(
			FString::Printf(TEXT("T-ENG-21 Negative fixture (32.0 cm synthetic tuft) reliably fails <= 24.0 cm check (got %.2f cm)"), SyntheticHeightCm),
			bSyntheticPassed);

		const UStaticMesh* TurfMesh = LoadObject<UStaticMesh>(
			nullptr, TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01"));
		if (TurfMesh)
		{
			double ScaledOversizedHeightCm = 0.0;
			const bool bScaledPassed = EvaluateClearingTurfHeightT21(TurfMesh->GetBoundingBox(), 1.35f, ScaledOversizedHeightCm);
			Test.TestFalse(
				FString::Printf(TEXT("T-ENG-21 Negative fixture (1.35x ScaleZ tuft) reliably fails <= 24.0 cm check (got %.2f cm)"), ScaledOversizedHeightCm),
				bScaledPassed);
		}
	}

	void VerifyPadFootprintsAndEcoclineT21(
		FAutomationTestBase& Test,
		UWorld* World,
		const TArray<FMurimClearingPadDescT21>& Pads,
		const FMurimTerrainGridT20& H16Grid,
		const FMurimTerrainGridT20& ClearingMask,
		const FMurimTerrainGridT20& StreambedMask)
	{
		constexpr int32 Res = 2521;
		constexpr int32 Origin = Res / 2;
		constexpr int32 FringeCellM = 12;
		constexpr int32 JitterM = 2;
		static const FVector2D Compass[8] = {
			{1.0, 0.0}, {0.7071067811865476, 0.7071067811865476}, {0.0, 1.0}, {-0.7071067811865476, 0.7071067811865476},
			{-1.0, 0.0}, {-0.7071067811865476, -0.7071067811865476}, {0.0, -1.0}, {0.7071067811865476, -0.7071067811865476}
		};

		int32 AuditedPropCount = 0;
		int32 FootprintOverlapViolations = 0;
		int32 SaplingViolations = 0;
		TArray<int32> PlacedFringeCounts;
		PlacedFringeCounts.SetNumZeroed(Res * Res);

		auto AuditInstance = [&](const UStaticMesh* Sm, const FTransform& Xf)
		{
			if (!Sm)
			{
				return;
			}
			const FString Name = Sm->GetName();
			if (!Name.StartsWith(TEXT("SM_Tree_")) && !Name.StartsWith(TEXT("SM_Bamboo_"))
				&& !Name.StartsWith(TEXT("SM_Groundcover_")) && !Name.StartsWith(TEXT("SM_Rock_"))
				&& !Name.StartsWith(TEXT("SM_Debris_")) && !Name.StartsWith(TEXT("SM_Aquatic_")))
			{
				return;
			}
			if (Name == TEXT("SM_Groundcover_ClearingTurf_01"))
			{
				return;
			}
			++AuditedPropCount;

			const FVector Loc = Xf.GetLocation();
			const float Ct = ClearingMask.SampleMask(Loc.X, Loc.Y);
			const double RadiusCm = ComputePropFootprintCmT21(Sm, Xf);

			bool bOverlapsCore = (Ct >= 0.75f);
			if (!bOverlapsCore && RadiusCm > 0.0)
			{
				for (int32 Dir = 0; Dir < 8; ++Dir)
				{
					const double Px = Loc.X + RadiusCm * Compass[Dir].X;
					const double Py = Loc.Y + RadiusCm * Compass[Dir].Y;
					if (ClearingMask.SampleMask(Px, Py) >= 0.75f)
					{
						bOverlapsCore = true;
						break;
					}
				}
			}
			if (bOverlapsCore)
			{
				++FootprintOverlapViolations;
			}

			const double ScaleX = FMath::Abs(Xf.GetScale3D().X);
			const bool bIsSapling = Name.StartsWith(TEXT("SM_Tree_")) && ScaleX < 0.81;
			if (bIsSapling && Ct >= 0.32f)
			{
				++SaplingViolations;
			}

			if (Name == TEXT("SM_Groundcover_Wildflower_01") || Name == TEXT("SM_Groundcover_Shrub_01") || bIsSapling)
			{
				const int32 Col = FMath::Clamp(FMath::RoundToInt(Loc.X / 100.0) + Origin, 0, Res - 1);
				const int32 Row = FMath::Clamp(FMath::RoundToInt(Loc.Y / 100.0) + Origin, 0, Res - 1);
				PlacedFringeCounts[Row * Res + Col] += 1;
			}
		};

		for (TActorIterator<AActor> It(World); It; ++It)
		{
			const AActor* Actor = *It;
			if (!Actor)
			{
				continue;
			}
			if (const AStaticMeshActor* SmActor = Cast<AStaticMeshActor>(Actor))
			{
				if (const UStaticMeshComponent* Mc = SmActor->GetStaticMeshComponent())
				{
					AuditInstance(Mc->GetStaticMesh(), Actor->GetActorTransform());
				}
			}
			else
			{
				TArray<UInstancedStaticMeshComponent*> IsmComps;
				Actor->GetComponents(IsmComps);
				for (const UInstancedStaticMeshComponent* Ism : IsmComps)
				{
					const UStaticMesh* Sm = Ism ? Ism->GetStaticMesh() : nullptr;
					if (!Sm)
					{
						continue;
					}
					for (int32 I = 0; I < Ism->GetInstanceCount(); ++I)
					{
						FTransform Xf;
						Ism->GetInstanceTransform(I, Xf, true);
						AuditInstance(Sm, Xf);
					}
				}
			}
		}

		Test.TestTrue(FString::Printf(TEXT("T-ENG-21 Audited > 1000 placed props (got %d)"), AuditedPropCount), AuditedPropCount > 1000);
		Test.TestEqual(TEXT("T-ENG-21 0 prop 8-point footprint overlaps inside ClearingTurf >= 0.75"), FootprintOverlapViolations, 0);
		Test.TestEqual(TEXT("T-ENG-21 0 saplings at ClearingTurf >= 0.32"), SaplingViolations, 0);

		// Build 2521x2521 dry, core, search, and jittered PCG envelope masks
		TArray<float> CtGrid;
		TArray<uint8> DryGrid;
		TArray<uint8> CoreGrid;
		TArray<uint8> SearchGrid;
		TArray<uint8> EnvelopeGrid;
		CtGrid.SetNumUninitialized(Res * Res);
		DryGrid.SetNumUninitialized(Res * Res);
		CoreGrid.SetNumUninitialized(Res * Res);
		SearchGrid.SetNumZeroed(Res * Res);
		EnvelopeGrid.SetNumZeroed(Res * Res);

		for (int32 Row = 0; Row < Res; ++Row)
		{
			for (int32 Col = 0; Col < Res; ++Col)
			{
				const int32 Idx = Row * Res + Col;
				const float CtVal = ClearingMask.ReadNormPixel(Col, Row);
				const float SbVal = StreambedMask.ReadNormPixel(Col, Row);
				CtGrid[Idx] = CtVal;
				DryGrid[Idx] = (SbVal < 0.10f) ? 1 : 0;
				CoreGrid[Idx] = (CtVal >= 0.75f) ? 1 : 0;
			}
		}

		for (int32 Gr = 0; Gr < Res; Gr += FringeCellM)
		{
			const int32 R1 = FMath::Min(Res, Gr + FringeCellM);
			for (int32 Gc = 0; Gc < Res; Gc += FringeCellM)
			{
				const int32 C1 = FMath::Min(Res, Gc + FringeCellM);
				bool bHit = false;
				for (int32 R = Gr; R < R1 && !bHit; ++R)
				{
					for (int32 C = Gc; C < C1; ++C)
					{
						const int32 Idx = R * Res + C;
						if (CtGrid[Idx] >= 0.10f && !CoreGrid[Idx] && DryGrid[Idx])
						{
							bHit = true;
							break;
						}
					}
				}
				if (bHit)
				{
					for (int32 R = Gr; R < R1; ++R)
					{
						for (int32 C = Gc; C < C1; ++C)
						{
							SearchGrid[R * Res + C] = 1;
						}
					}
				}
			}
		}

		for (int32 Row = 0; Row < Res; ++Row)
		{
			const int32 R0 = FMath::Max(0, Row - JitterM);
			const int32 R1 = FMath::Min(Res - 1, Row + JitterM);
			for (int32 Col = 0; Col < Res; ++Col)
			{
				const int32 Idx = Row * Res + Col;
				if (!DryGrid[Idx])
				{
					continue;
				}
				if (SearchGrid[Idx])
				{
					EnvelopeGrid[Idx] = 1;
					continue;
				}
				const int32 C0 = FMath::Max(0, Col - JitterM);
				const int32 C1 = FMath::Min(Res - 1, Col + JitterM);
				bool bNear = false;
				for (int32 R = R0; R <= R1 && !bNear; ++R)
				{
					for (int32 C = C0; C <= C1; ++C)
					{
						if (SearchGrid[R * Res + C])
						{
							bNear = true;
							break;
						}
					}
				}
				EnvelopeGrid[Idx] = bNear ? 1 : 0;
			}
		}

		// Assign each (search | core) & dry pixel to its closest pad (matching pad_radius^2 + ((z - elev)/14)^2)
		TArray<int8> PadLabel;
		PadLabel.Init(-1, Res * Res);
		for (int32 Row = 0; Row < Res; ++Row)
		{
			const double WorldYM = static_cast<double>(Row - Origin);
			for (int32 Col = 0; Col < Res; ++Col)
			{
				const int32 Idx = Row * Res + Col;
				if (!((SearchGrid[Idx] || CoreGrid[Idx]) && DryGrid[Idx]))
				{
					continue;
				}
				const double WorldXM = static_cast<double>(Col - Origin);
				const double HeightM = H16Grid.PixelHeightCm(Col, Row) * 0.01;
				int8 BestPad = 0;
				double BestScore = DBL_MAX;
				for (int32 P = 0; P < Pads.Num(); ++P)
				{
					const double Rn = ComputePadRadiusNormT21(WorldXM, WorldYM, Pads[P]);
					const double Dz = (HeightM - Pads[P].TargetElevationM) / 14.0;
					const double Score = Rn * Rn + Dz * Dz;
					if (Score < BestScore)
					{
						BestScore = Score;
						BestPad = static_cast<int8>(P);
					}
				}
				PadLabel[Idx] = BestPad;
			}
		}

		// Gaussian-smoothed gradient of ClearingTurf (sigma = 6 px = FringeCellM / 2) for outward edge normals
		constexpr int32 GaussRad = 18;
		constexpr double GaussSigma = 6.0;
		double Kernel[GaussRad * 2 + 1];
		double KernelSum = 0.0;
		for (int32 K = -GaussRad; K <= GaussRad; ++K)
		{
			const double W = FMath::Exp(-0.5 * (K * K) / (GaussSigma * GaussSigma));
			Kernel[K + GaussRad] = W;
			KernelSum += W;
		}
		for (double& W : Kernel) { W /= KernelSum; }

		TArray<float> TempSmooth;
		TArray<float> SmoothCt;
		TempSmooth.SetNumUninitialized(Res * Res);
		SmoothCt.SetNumUninitialized(Res * Res);
		for (int32 Row = 0; Row < Res; ++Row)
		{
			for (int32 Col = 0; Col < Res; ++Col)
			{
				double Acc = 0.0;
				for (int32 K = -GaussRad; K <= GaussRad; ++K)
				{
					const int32 Sc = FMath::Clamp(Col + K, 0, Res - 1);
					Acc += static_cast<double>(CtGrid[Row * Res + Sc]) * Kernel[K + GaussRad];
				}
				TempSmooth[Row * Res + Col] = static_cast<float>(Acc);
			}
		}
		for (int32 Row = 0; Row < Res; ++Row)
		{
			for (int32 Col = 0; Col < Res; ++Col)
			{
				double Acc = 0.0;
				for (int32 K = -GaussRad; K <= GaussRad; ++K)
				{
					const int32 Sr = FMath::Clamp(Row + K, 0, Res - 1);
					Acc += static_cast<double>(TempSmooth[Sr * Res + Col]) * Kernel[K + GaussRad];
				}
				SmoothCt[Row * Res + Col] = static_cast<float>(Acc);
			}
		}

		// 4-connected components of CoreGrid for largest pad core contour
		TArray<int32> CompId;
		CompId.Init(0, Res * Res);
		int32 NextComp = 1;
		TArray<int32> BfsQueue;
		for (int32 StartIdx = 0; StartIdx < Res * Res; ++StartIdx)
		{
			if (!CoreGrid[StartIdx] || CompId[StartIdx] != 0)
			{
				continue;
			}
			const int32 CurComp = NextComp++;
			CompId[StartIdx] = CurComp;
			BfsQueue.Reset();
			BfsQueue.Add(StartIdx);
			for (int32 Q = 0; Q < BfsQueue.Num(); ++Q)
			{
				const int32 Cur = BfsQueue[Q];
				const int32 R = Cur / Res;
				const int32 C = Cur % Res;
				const int32 Neighbors[4][2] = {{R - 1, C}, {R + 1, C}, {R, C - 1}, {R, C + 1}};
				for (const auto& Nb : Neighbors)
				{
					if (Nb[0] >= 0 && Nb[0] < Res && Nb[1] >= 0 && Nb[1] < Res)
					{
						const int32 NIdx = Nb[0] * Res + Nb[1];
						if (CoreGrid[NIdx] && CompId[NIdx] == 0)
						{
							CompId[NIdx] = CurComp;
							BfsQueue.Add(NIdx);
						}
					}
				}
			}
		}

		// Exterior background mask (!CoreGrid reachable from image border) to fill interior holes cleanly
		TArray<uint8> ExteriorGrid;
		ExteriorGrid.SetNumZeroed(Res * Res);
		BfsQueue.Reset();
		for (int32 Col = 0; Col < Res; ++Col)
		{
			if (!CoreGrid[Col]) { ExteriorGrid[Col] = 1; BfsQueue.Add(Col); }
			const int32 BotIdx = (Res - 1) * Res + Col;
			if (!CoreGrid[BotIdx] && !ExteriorGrid[BotIdx]) { ExteriorGrid[BotIdx] = 1; BfsQueue.Add(BotIdx); }
		}
		for (int32 Row = 1; Row < Res - 1; ++Row)
		{
			const int32 LeftIdx = Row * Res;
			const int32 RightIdx = Row * Res + (Res - 1);
			if (!CoreGrid[LeftIdx] && !ExteriorGrid[LeftIdx]) { ExteriorGrid[LeftIdx] = 1; BfsQueue.Add(LeftIdx); }
			if (!CoreGrid[RightIdx] && !ExteriorGrid[RightIdx]) { ExteriorGrid[RightIdx] = 1; BfsQueue.Add(RightIdx); }
		}
		for (int32 Q = 0; Q < BfsQueue.Num(); ++Q)
		{
			const int32 Cur = BfsQueue[Q];
			const int32 R = Cur / Res;
			const int32 C = Cur % Res;
			const int32 Neighbors[4][2] = {{R - 1, C}, {R + 1, C}, {R, C - 1}, {R, C + 1}};
			for (const auto& Nb : Neighbors)
			{
				if (Nb[0] >= 0 && Nb[0] < Res && Nb[1] >= 0 && Nb[1] < Res)
				{
					const int32 NIdx = Nb[0] * Res + Nb[1];
					if (!CoreGrid[NIdx] && !ExteriorGrid[NIdx])
					{
						ExteriorGrid[NIdx] = 1;
						BfsQueue.Add(NIdx);
					}
				}
			}
		}

		// Per-pad 6-bin ecocline density curve & edge-normal PCG transition width (14-24 m)
		constexpr double BinEdges[7] = {0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72};
		for (int32 P = 0; P < Pads.Num(); ++P)
		{
			const FMurimClearingPadDescT21& Pad = Pads[P];
			int32 BinArea[6] = {};
			double BinPlaced[6] = {};
			double BinExpectedSum[6] = {};
			int32 CoreInstances = 0;
			TMap<int32, int32> PadCompCounts;

			for (int32 Idx = 0; Idx < Res * Res; ++Idx)
			{
				if (PadLabel[Idx] != P)
				{
					continue;
				}
				const float Ct = CtGrid[Idx];
				const int32 Placed = PlacedFringeCounts[Idx];
				if (Ct >= 0.75f)
				{
					CoreInstances += Placed;
				}
				if (CompId[Idx] > 0)
				{
					PadCompCounts.FindOrAdd(CompId[Idx]) += 1;
				}
				if (Ct >= 0.12f && Ct < 0.72f)
				{
					for (int32 B = 0; B < 6; ++B)
					{
						if (Ct >= BinEdges[B] && Ct < BinEdges[B + 1])
						{
							++BinArea[B];
							BinPlaced[B] += static_cast<double>(Placed);
							BinExpectedSum[B] += ComputeEcoclineProbT21(static_cast<double>(Ct));
							break;
						}
					}
				}
			}
			Test.TestEqual(FString::Printf(TEXT("T-ENG-21 Pad %s 0 core fringe instances"), *Pad.Id), CoreInstances, 0);

			double Density[6] = {};
			double ExpectedMean[6] = {};
			bool bAllBinsPopulated = true;
			for (int32 B = 0; B < 6; ++B)
			{
				if (BinArea[B] <= 0)
				{
					bAllBinsPopulated = false;
				}
				else
				{
					Density[B] = 100.0 * BinPlaced[B] / static_cast<double>(BinArea[B]);
					ExpectedMean[B] = BinExpectedSum[B] / static_cast<double>(BinArea[B]);
				}
			}
			Test.TestTrue(FString::Printf(TEXT("T-ENG-21 Pad %s all 6 ecocline bins non-empty"), *Pad.Id), bAllBinsPopulated);

			// Pearson correlation r(Density, ExpectedMean)
			double MeanD = 0.0, MeanE = 0.0;
			for (int32 B = 0; B < 6; ++B)
			{
				MeanD += Density[B];
				MeanE += ExpectedMean[B];
			}
			MeanD /= 6.0;
			MeanE /= 6.0;
			double Num = 0.0, DenD = 0.0, DenE = 0.0;
			for (int32 B = 0; B < 6; ++B)
			{
				const double Dd = Density[B] - MeanD;
				const double De = ExpectedMean[B] - MeanE;
				Num += Dd * De;
				DenD += Dd * Dd;
				DenE += De * De;
			}
			const double PearsonR = (DenD > 1e-12 && DenE > 1e-12) ? (Num / FMath::Sqrt(DenD * DenE)) : 0.0;
			const bool bMonotonic = Density[0] >= Density[1] && Density[1] >= Density[2] && Density[2] >= Density[3]
				&& Density[3] >= Density[4] && Density[4] >= Density[5]
				&& Density[0] > Density[2] && Density[2] > Density[4];
			Test.TestTrue(
				FString::Printf(
					TEXT("T-ENG-21 Pad %s 6-bin ecocline monotonic (%.3f, %.3f, %.3f, %.3f, %.3f, %.3f)"),
					*Pad.Id, Density[0], Density[1], Density[2], Density[3], Density[4], Density[5]),
				bMonotonic);
			Test.TestTrue(
				FString::Printf(TEXT("T-ENG-21 Pad %s 6-bin ecocline correlation r >= 0.85 (got %.4f)"), *Pad.Id, PearsonR),
				PearsonR >= 0.85);

			// Find largest core component for this pad and trace outward normal rays
			int32 BestCompId = 0;
			int32 BestCompSize = 0;
			for (const TPair<int32, int32>& Pair : PadCompCounts)
			{
				if (Pair.Value > BestCompSize)
				{
					BestCompSize = Pair.Value;
					BestCompId = Pair.Key;
				}
			}
			Test.TestTrue(FString::Printf(TEXT("T-ENG-21 Pad %s largest core component > 0 (got %d)"), *Pad.Id, BestCompSize), BestCompSize > 0);
			if (BestCompId <= 0)
			{
				continue;
			}

			double SumPcgWidthM = 0.0;
			double SumRawWidthM = 0.0;
			int32 RayCount = 0;
			for (int32 Row = 1; Row < Res - 1; ++Row)
			{
				for (int32 Col = 1; Col < Res - 1; ++Col)
				{
					const int32 Idx = Row * Res + Col;
					if (CompId[Idx] != BestCompId)
					{
						continue;
					}
					const bool bIsEdge = (CompId[(Row - 1) * Res + Col] != BestCompId && ExteriorGrid[(Row - 1) * Res + Col])
						|| (CompId[(Row + 1) * Res + Col] != BestCompId && ExteriorGrid[(Row + 1) * Res + Col])
						|| (CompId[Row * Res + (Col - 1)] != BestCompId && ExteriorGrid[Row * Res + (Col - 1)])
						|| (CompId[Row * Res + (Col + 1)] != BestCompId && ExteriorGrid[Row * Res + (Col + 1)]);
					if (!bIsEdge)
					{
						continue;
					}
					const double Gx = 0.5 * (SmoothCt[Row * Res + (Col + 1)] - SmoothCt[Row * Res + (Col - 1)]);
					const double Gy = 0.5 * (SmoothCt[(Row + 1) * Res + Col] - SmoothCt[(Row - 1) * Res + Col]);
					const double Norm = FMath::Sqrt(Gx * Gx + Gy * Gy);
					if (Norm <= 1e-8)
					{
						continue;
					}
					const double DirX = -Gx / Norm;
					const double DirY = -Gy / Norm;

					int32 StartStep = -1;
					int32 PcgStopStep = -1;
					int32 RawStopStep = -1;
					for (int32 K = 0; K < 300; ++K)
					{
						const double DistPx = 0.5 * static_cast<double>(K);
						const double Rx = static_cast<double>(Col) + DirX * DistPx;
						const double Ry = static_cast<double>(Row) + DirY * DistPx;
						const float RayCt = ClearingMask.SampleMaskBilinear(Rx, Ry);
						const int32 Nc = FMath::Clamp(FMath::RoundToInt(Rx), 0, Res - 1);
						const int32 Nr = FMath::Clamp(FMath::RoundToInt(Ry), 0, Res - 1);
						const bool bInEnv = EnvelopeGrid[Nr * Res + Nc] != 0;
						if (StartStep < 0 && RayCt < 0.75f)
						{
							StartStep = K;
						}
						const bool bReentry = (StartStep >= 0 && K > StartStep && RayCt >= 0.75f);
						if (PcgStopStep < 0 && (!bInEnv || bReentry))
						{
							PcgStopStep = K;
						}
						if (RawStopStep < 0 && (RayCt < 0.08f || bReentry))
						{
							RawStopStep = K;
						}
						if (PcgStopStep >= 0 && RawStopStep >= 0)
						{
							break;
						}
					}
					if (StartStep >= 0 && PcgStopStep >= 0 && RawStopStep >= 0)
					{
						SumPcgWidthM += 0.5 * static_cast<double>(FMath::Max(0, PcgStopStep - StartStep));
						SumRawWidthM += 0.5 * static_cast<double>(FMath::Max(0, RawStopStep - StartStep));
						++RayCount;
					}
				}
			}
			Test.TestTrue(FString::Printf(TEXT("T-ENG-21 Pad %s edge-normal rays resolved > 0 (got %d)"), *Pad.Id, RayCount), RayCount > 0);
			if (RayCount > 0)
			{
				const double MeanPcgWidthM = SumPcgWidthM / static_cast<double>(RayCount);
				const double MeanRawWidthM = SumRawWidthM / static_cast<double>(RayCount);
				Test.AddInfo(FString::Printf(
					TEXT("T-ENG-21 Pad %s: PCG fringe width=%.2f m (target 14-24 m), raw mask falloff=%.2f m, r=%.4f"),
					*Pad.Id, MeanPcgWidthM, MeanRawWidthM, PearsonR));
				Test.TestTrue(
					FString::Printf(TEXT("T-ENG-21 Pad %s PCG clearing-edge width in [14.0, 24.0] m (got %.2f m; raw mask=%.2f m)"),
						*Pad.Id, MeanPcgWidthM, MeanRawWidthM),
					MeanPcgWidthM >= 14.0 && MeanPcgWidthM <= 24.0);
			}
		}
	}
}

// T-ENG-21: v0.1.6 Protected-Ground short-turf compliance, negative oversized fixture, 4-pad 8-point footprint audit & continuous ecocline curve.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimProtectedGroundTurfAndEcoclineT21Test,
	"MurimGame.Integration.T_ENG_21_ProtectedGroundTurfAndEcoclineAudit",
	GMurimIntegrationTestFlags)

bool FMurimProtectedGroundTurfAndEcoclineT21Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TArray<FMurimClearingPadDescT21> Pads;
	if (!LoadClearingPadsFromValleyBoundsT21(*this, Pads))
	{
		return false;
	}

	FMurimTerrainGridT20 H16Grid;
	FMurimTerrainGridT20 ClearingGrid;
	FMurimTerrainGridT20 StreambedGrid;
	TestTrue(TEXT("T-ENG-21 Loaded T_HomeValley_H16 grid"), H16Grid.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_H16.T_HomeValley_H16")));
	TestTrue(TEXT("T-ENG-21 Loaded T_HomeValley_Mask_ClearingTurf grid"), ClearingGrid.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_ClearingTurf.T_HomeValley_Mask_ClearingTurf")));
	TestTrue(TEXT("T-ENG-21 Loaded T_HomeValley_Mask_Streambed grid"), StreambedGrid.Load(TEXT("/Game/Environment/Assets/Ground/T_HomeValley_Mask_Streambed.T_HomeValley_Mask_Streambed")));

	VerifyClearingTurfAndNegativeFixtureT21(*this, Refs.World, ClearingGrid);
	VerifyPadFootprintsAndEcoclineT21(*this, Refs.World, Pads, H16Grid, ClearingGrid, StreambedGrid);

	return !HasAnyErrors();
}
