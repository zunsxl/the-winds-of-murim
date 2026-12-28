/*
 * Upstream Art-Pipeline Traceability (consumed by T-ENG-12 and T-ENG-15):
 * Staged and imported .uasset/.umap deliverables loaded by T-ENG-12 / T-ENG-15 are validated
 * upstream via `tools/art/lint_art.py --require-imported` across test-plan checks:
 *   LINT-ART-01, LINT-ART-02, LINT-ART-03, LINT-ART-04,
 *   LINT-ART-05, LINT-ART-06, LINT-ART-07, LINT-ART-08,
 *   LINT-ART-09, LINT-ART-10, LINT-ART-11, LINT-ART-12.
 */

#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Tests/MurimCityDataScope.h"
#include "World/MurimBerthActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"
#include "Components/BoxComponent.h"
#include "Components/Button.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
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
#include "Engine/PointLight.h"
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
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/Compression.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CoreDelegates.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Templates/UniquePtr.h"
#include "MurimDistrictModel.h"
#include "NiagaraActor.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceArrayFloat.h"
#include "NiagaraDataInterfaceArrayFunctionLibrary.h"
#include "NiagaraParameterStore.h"
#include "NiagaraSystem.h"
#include "NiagaraTypes.h"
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
#include "Materials/MaterialExpressionCollectionParameter.h"
#include "Materials/MaterialExpressionConstant.h"
#include "Materials/MaterialExpressionCustom.h"
#include "Materials/MaterialExpressionScalarParameter.h"
#include "Materials/MaterialExpressionTextureSample.h"
#include "Materials/MaterialExpressionTime.h"
#include "Materials/MaterialFunction.h"
#include "Modules/ModuleManager.h"
#include "RHI.h"
#include "StaticMeshCompiler.h"
#endif

namespace
{
constexpr EAutomationTestFlags GMurimIntegrationTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

void FinishIntegrationStaticMeshCompilation(UStaticMesh* Mesh = nullptr)
{
#if WITH_EDITOR
	if (Mesh)
	{
		FStaticMeshCompilingManager::Get().FinishCompilation({Mesh});
	}
	else
	{
		FStaticMeshCompilingManager::Get().FinishAllCompilation();
	}
#else
	(void)Mesh;
#endif
}

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
void ClearMurimV3PartitionCache();
#endif

/**
 * Loads /Game/Maps/L_Shuangjin into an isolated EWorldType::Game world
 * and tears it down deterministically when destroyed.
 */
struct FMurimScopedShuangjinWorld
{
	UGameInstance* GameInstance = nullptr;
	UWorld* World = nullptr;
	UWorld* PreviousGWorld = nullptr;
	bool bPreviousPlayInEditorWorld = false;
	EWorldType::Type ActiveWorldType = EWorldType::Game;
	bool bActivePlayInEditorWorld = false;
	FString LoadError;

	bool LoadShuangjin()
	{
		if (!GEngine)
		{
			LoadError = TEXT("GEngine unavailable");
			return false;
		}
#if WITH_EDITOR
		// Partitioned actors only exist once the editor has opened the map. It used to be the startup map.
		if (GIsEditor && !IsRunningGame() && FindPackage(nullptr, MurimAssetPaths::ShuangjinMap) == nullptr)
		{
			const FString MapFile = FPackageName::LongPackageNameToFilename(MurimAssetPaths::ShuangjinMap,
			                                                                FPackageName::GetMapPackageExtension());
			GEngine->Exec(GWorld, *FString::Printf(TEXT("MAP LOAD FILE=\"%s\" TEMPLATE=0 SHOWPROGRESS=0"), *MapFile));
		}
#endif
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

		// If EditorStartupMap already initialized L_Shuangjin in the Editor process,
		// duplicate it as a PIE world so WorldPartition's always-loaded OFPA actors
		// (ALandscape, LandscapeStreamingProxy, water, buildings, HISMC) are cloned cleanly.
		if (FindPackage(nullptr, MurimAssetPaths::ShuangjinMap) != nullptr)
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
				        AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
			    }
		    });

		const FURL MapUrl(nullptr, MurimAssetPaths::ShuangjinMap, TRAVEL_Absolute);
		const bool bLoaded = GEngine->LoadMap(*Context, MapUrl, nullptr, LoadError);
		FWorldDelegates::OnWorldInitializedActors.Remove(InitActorsHandle);
		if (!bLoaded)
		{
			GWorld = PreviousGWorld;
			GIsPlayInEditorWorld = bPreviousPlayInEditorWorld;
			return false;
		}
		World = Context->World();
		if (World)
		{
			ActiveWorldType = World->WorldType;
			bActivePlayInEditorWorld = GIsPlayInEditorWorld;
			World->AddToRoot();
			FinishIntegrationStaticMeshCompilation();
		}
		return World != nullptr;
	}

	void SuspendBetweenTests()
	{
		if (GameInstance)
		{
			if (FWorldContext* Context = GameInstance->GetWorldContext())
			{
				Context->WorldType = EWorldType::Inactive;
			}
		}
		if (World)
		{
			World->WorldType = EWorldType::Inactive;
		}
		if (PreviousGWorld)
		{
			GWorld = PreviousGWorld;
		}
		GIsPlayInEditorWorld = bPreviousPlayInEditorWorld;
	}

	void ResumeForTest()
	{
		if (GameInstance)
		{
			if (FWorldContext* Context = GameInstance->GetWorldContext())
			{
				Context->WorldType = ActiveWorldType;
			}
		}
		if (World)
		{
			World->WorldType = ActiveWorldType;
			GWorld = World;
		}
		GIsPlayInEditorWorld = bActivePlayInEditorWorld;
	}

	~FMurimScopedShuangjinWorld()
	{
		if (GameInstance)
		{
			if (FWorldContext* Context = GameInstance->GetWorldContext())
			{
				Context->WorldType = ActiveWorldType;
			}
		}
		if (World)
		{
			World->WorldType = ActiveWorldType;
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

/**
 * Reuses one loaded L_Shuangjin PIE world across contiguous MurimGame.Integration.* tests and
 * tears it down immediately before any non-integration test starts, after the batch, or on pre-exit.
 */
struct FSharedShuangjinWorldCache
{
	TUniquePtr<FMurimScopedShuangjinWorld> Cached;
	bool bHooksRegistered = false;
	FDelegateHandle TestStartHandle;
	FDelegateHandle AfterAllTestsHandle;
	FDelegateHandle PreExitHandle;

	static FSharedShuangjinWorldCache& Get()
	{
		static FSharedShuangjinWorldCache Instance;
		return Instance;
	}

	void EnsureHooksRegistered()
	{
		if (bHooksRegistered)
		{
			return;
		}
		bHooksRegistered = true;
		TestStartHandle = FAutomationTestFramework::Get().OnTestStartEvent.AddLambda(
		    [this](FAutomationTestBase* NextTest)
		    {
			    if (!NextTest || !NextTest->GetBeautifiedTestName().StartsWith(TEXT("MurimGame.Integration.")))
			    {
				    Release();
			    }
		    });
		AfterAllTestsHandle =
		    FAutomationTestFramework::Get().OnAfterAllTestsEvent.AddLambda([this]() { Release(); });
		PreExitHandle = FCoreDelegates::OnEnginePreExit.AddLambda([this]() { Shutdown(); });
	}

	FMurimScopedShuangjinWorld* Acquire(bool& bOutReused, FString& OutLoadError)
	{
		EnsureHooksRegistered();
		if (Cached && Cached->World && IsValid(Cached->World) && IsValid(Cached->GameInstance))
		{
			bOutReused = true;
			return Cached.Get();
		}
		Cached.Reset();
		bOutReused = false;
		TUniquePtr<FMurimScopedShuangjinWorld> Fresh = MakeUnique<FMurimScopedShuangjinWorld>();
		if (!Fresh->LoadShuangjin())
		{
			OutLoadError = Fresh->LoadError;
			return nullptr;
		}
		Cached = MoveTemp(Fresh);
		return Cached.Get();
	}

	void Release()
	{
#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
		ClearMurimV3PartitionCache();
#endif
		Cached.Reset();
	}

	void Shutdown()
	{
		Release();
		if (bHooksRegistered)
		{
			FAutomationTestFramework::Get().OnTestStartEvent.Remove(TestStartHandle);
			FAutomationTestFramework::Get().OnAfterAllTestsEvent.Remove(AfterAllTestsHandle);
			FCoreDelegates::OnEnginePreExit.Remove(PreExitHandle);
			TestStartHandle.Reset();
			AfterAllTestsHandle.Reset();
			PreExitHandle.Reset();
			bHooksRegistered = false;
		}
	}
};

struct FMurimIntegrationRefs
{
	// These checks belong to the v0.2.20 inspection city, which stays loadable beside the crossings.
	FMurimScopedCityData CityData{EMurimCityData::InspectionCity};
	FMurimScopedShuangjinWorld* ActiveSharedWorld = nullptr;
	UWorld* World = nullptr;
	AMurimGameMode* GM = nullptr;
	AMurimPlayerController* PC = nullptr;
	AMurimGhostCamera* GhostCamera = nullptr;
	UMurimTimeWeatherSubsystem* TW = nullptr;
	UMurimUISubsystem* UI = nullptr;
	UMurimDoorRegistrySubsystem* DoorRegistry = nullptr;

	~FMurimIntegrationRefs()
	{
		if (ActiveSharedWorld)
		{
			ActiveSharedWorld->SuspendBetweenTests();
			ActiveSharedWorld = nullptr;
		}
	}

	bool Init(FAutomationTestBase& Test)
	{
		bool bReused = false;
		FString LoadError;
		FMurimScopedShuangjinWorld* SharedWorld = FSharedShuangjinWorldCache::Get().Acquire(bReused, LoadError);
		if (!SharedWorld)
		{
			Test.AddError(FString::Printf(TEXT("T-ENG-12 LoadMap failed: %s"), *LoadError));
			return false;
		}
		ActiveSharedWorld = SharedWorld;
		ActiveSharedWorld->ResumeForTest();
		World = SharedWorld->World;
		GM = World->GetAuthGameMode<AMurimGameMode>();
		PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController());
		TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		UI = World->GetSubsystem<UMurimUISubsystem>();
		DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
		if (UI)
		{
			UI->EnsureUiInitialized();
		}
		if (bReused)
		{
			if (PC)
			{
				PC->ClearHeldInputs();
			}
#if !UE_BUILD_SHIPPING
			if (TW)
			{
				TW->ClearForcedSeed();
				TW->SetLampTestWeights(TOptional<float>(), TOptional<float>());
				TW->SetForceShuangjinCityModeForTest(TOptional<bool>());
			}
#endif
			if (GM)
			{
				GM->ReturnToTitle();
			}
			if (DoorRegistry)
			{
				DoorRegistry->ResetAllDoorsToClosed();
			}
		}
		GhostCamera = GM ? GM->GetGhostCamera() : nullptr;

		Test.TestNotNull(TEXT("T-ENG-12 L_Shuangjin AMurimGameMode active"), GM);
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
	Test.TestEqual(FString::Printf(TEXT("%s SessionState == TitleScreen"), PhaseTag),
	               static_cast<uint8>(Refs.GM->GetSessionState()),
	               static_cast<uint8>(EMurimGameSessionState::TitleScreen));
	if (Title)
	{
		Test.TestEqual(FString::Printf(TEXT("%s TitleScreen visible"), PhaseTag),
		               static_cast<uint8>(Title->GetVisibility()), static_cast<uint8>(ESlateVisibility::Visible));
		Test.TestTrue(TEXT("T-ENG-12 Title Start button enabled"),
		              Title->GetStartButton() && Title->GetStartButton()->GetIsEnabled());
		Test.TestTrue(TEXT("T-ENG-12 Title Settings button enabled"),
		              Title->GetSettingsButton() && Title->GetSettingsButton()->GetIsEnabled());
		Test.TestTrue(TEXT("T-ENG-12 Title Quit button enabled"),
		              Title->GetQuitButton() && Title->GetQuitButton()->GetIsEnabled());
	}
	if (PauseMenu)
	{
		Test.TestEqual(FString::Printf(TEXT("%s PauseMenu collapsed"), PhaseTag),
		               static_cast<uint8>(PauseMenu->GetVisibility()), static_cast<uint8>(ESlateVisibility::Collapsed));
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
	const double DriftDist =
	    FVector::Dist(FVector(OrbitBefore.PositionCm.X, OrbitBefore.PositionCm.Y, OrbitBefore.PositionCm.Z),
		              FVector(OrbitAfter.PositionCm.X, OrbitAfter.PositionCm.Y, OrbitAfter.PositionCm.Z));
	Test.TestTrue(FString::Printf(TEXT("%s Title drift moves smoothly"), PhaseTag), DriftDist > 20.0);
	Test.TestEqual(FString::Printf(TEXT("%s Clock remains inactive during Title drift"), PhaseTag),
	               Refs.TW->GetClockModel().GetTotalTicks(), TicksBefore);
}

void VerifyFreshSessionState(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs, const TCHAR* PhaseTag)
{
	UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget();
	UMurimHudBarWidget* Hud = Refs.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Refs.UI->GetCompassWidget();
	UMurimUserSettings* UserSettings = UMurimUserSettings::Get();
	const double ExpectedSavedSpeed = UserSettings ? UserSettings->GetBaseFlightSpeedCmPerSec() : 600.0;
	Test.TestEqual(FString::Printf(TEXT("%s SessionState == LiveCity"), PhaseTag),
	               static_cast<uint8>(Refs.GM->GetSessionState()),
	               static_cast<uint8>(EMurimGameSessionState::LiveCity));
	if (Title)
	{
		Test.TestEqual(FString::Printf(TEXT("%s TitleScreen collapsed"), PhaseTag),
		               static_cast<uint8>(Title->GetVisibility()), static_cast<uint8>(ESlateVisibility::Collapsed));
	}
	Test.TestFalse(FString::Printf(TEXT("%s HUD hide flag cleared"), PhaseTag), Refs.GM->IsHudHidden());
	Test.TestTrue(FString::Printf(TEXT("%s HUD visible"), PhaseTag), Refs.UI->IsHudActuallyVisible());
	Test.TestTrue(FString::Printf(TEXT("%s Compass visible"), PhaseTag),
	              Compass && Compass->GetVisibility() != ESlateVisibility::Collapsed);

	Test.TestEqual(FString::Printf(TEXT("%s Year == 1"), PhaseTag), Refs.TW->GetYear(), 1);
	Test.TestEqual(FString::Printf(TEXT("%s Season == Spring"), PhaseTag), static_cast<uint8>(Refs.TW->GetSeason()),
	               static_cast<uint8>(EMurimSeason::Spring));
	Test.TestEqual(FString::Printf(TEXT("%s Day == 1"), PhaseTag), Refs.TW->GetDayOfSeason(), 1);
	Test.TestEqual(FString::Printf(TEXT("%s TickInDay == 14400 (08:00)"), PhaseTag), Refs.TW->GetTickInDay(), 14400);
	Test.TestEqual(FString::Printf(TEXT("%s DayPhase == Day"), PhaseTag), static_cast<uint8>(Refs.TW->GetDayPhase()),
	               static_cast<uint8>(EMurimDayPhase::Day));
	Test.TestEqual(FString::Printf(TEXT("%s Weather == Clear"), PhaseTag),
	               static_cast<uint8>(Refs.TW->GetDisplayWeather()), static_cast<uint8>(EMurimWeatherState::Clear));
	Test.TestFalse(FString::Printf(TEXT("%s Clock running"), PhaseTag), Refs.TW->IsPaused());

	if (Hud)
	{
		Test.TestEqual(FString::Printf(TEXT("%s HUD calendar text"), PhaseTag), Hud->GetCalendarText(),
		               FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
		Test.TestEqual(FString::Printf(TEXT("%s HUD day phase text"), PhaseTag), Hud->GetDayPhaseText(),
		               FString(TEXT("Day")));
		Test.TestEqual(FString::Printf(TEXT("%s HUD weather text"), PhaseTag), Hud->GetWeatherText(),
		               FString(TEXT("Clear")));
		Test.TestFalse(FString::Printf(TEXT("%s Lean HUD has zero buttons"), PhaseTag),
		               Hud->HasAnyInteractiveButtons());
	}

	Test.TestFalse(FString::Printf(TEXT("%s Camera exited TitleDriftMode"), PhaseTag),
	               Refs.GhostCamera->IsTitleDriftMode());
	const FMurimGhostCameraPose Pose = Refs.GhostCamera->GetPose();
	Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn X == -17200"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.PositionCm.X, -17200.0, 1.0));
	Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Y == -1800"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.PositionCm.Y, -1800.0, 1.0));
	Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Z == 390"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.PositionCm.Z, 390.0, 1.0));
	Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Yaw == 12"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.YawDeg, 12.0, 0.1));
	Test.TestTrue(FString::Printf(TEXT("%s Twin-Ford Spawn Pitch == -4"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.PitchDeg, -4.0, 0.1));
	Test.TestTrue(FString::Printf(TEXT("%s Speed == saved BaseFlightSpeed"), PhaseTag),
	              FMath::IsNearlyEqual(Pose.ActiveSessionSpeedCmPerSec, ExpectedSavedSpeed, 0.5));

	for (AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
	{
		Test.TestTrue(FString::Printf(TEXT("%s Door %s reset to Closed"), PhaseTag, *Door->GetDoorId()),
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
		Test.TestFalse(TEXT("T-ENG-12 Working door opened prior to ReturnToTitle"),
		               TestDoor->GetDoorModel().IsFullyClosed());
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
	const double MovedDist =
	    FVector::Dist(FVector(BeforeMove.PositionCm.X, BeforeMove.PositionCm.Y, BeforeMove.PositionCm.Z),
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
		Test.TestEqual(TEXT("T-ENG-12 HUD reflects Day 2"), Hud->GetCalendarText(),
		               FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 2")));
	}

	// Toggle HUD hidden via F10
	Refs.GM->ToggleHudVisibility();
	Test.TestTrue(TEXT("T-ENG-12 F10 sets bHudHidden"), Refs.GM->IsHudHidden());
	Test.TestFalse(TEXT("T-ENG-12 F10 hides HUD"), Refs.UI->IsHudActuallyVisible());
}

void VerifyDualQuitTriggers(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
{
	int32 QuitBroadcastCount = 0;
	const FDelegateHandle QuitHandle =
	    Refs.GM->OnQuitRequested().AddLambda([&QuitBroadcastCount]() { ++QuitBroadcastCount; });

	// Esc menu -> Quit
	Refs.GM->HandleEscapePressed();
	Test.TestEqual(TEXT("T-ENG-12 Esc opens PauseMenu"), static_cast<uint8>(Refs.GM->GetSessionState()),
	               static_cast<uint8>(EMurimGameSessionState::PauseMenu));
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
	    &Theme.TitleWordmarkPath,      &Theme.TitlePanelPath,          &Theme.PrimaryButtonFramePath,
	    &Theme.HudBarFramePath,        &Theme.SunMoonDialBgPath,       &Theme.SunMoonDialNeedlePath,
	    &Theme.SeasonSpringIconPath,   &Theme.SeasonSummerIconPath,    &Theme.SeasonAutumnIconPath,
	    &Theme.SeasonWinterIconPath,   &Theme.WeatherClearIconPath,    &Theme.WeatherMistIconPath,
	    &Theme.WeatherRainIconPath,    &Theme.WeatherSnowIconPath,     &Theme.ReticleIdlePath,
	    &Theme.ReticleTargetPath,      &Theme.InteractPromptFramePath, &Theme.PassTimeDialPath,
	    &Theme.CompassRibbonFramePath, &Theme.CompassTicksPath,        &Theme.CompassCenterMarkPath,
	    &Theme.ModalFramePath,         &Theme.DividerLinePath,         &Theme.KeycapBadgePath,
	    &Theme.CursorDefaultPath,      &Theme.StateIdlePath,           &Theme.StateHoverPath,
	    &Theme.StatePressedPath,       &Theme.StateSelectedPath,       &Theme.StateDisabledPath,
	    &Theme.CheckboxOffPath,        &Theme.CheckboxOnPath,          &Theme.DropdownArrowPath,
	    &Theme.SliderTrackPath,        &Theme.SliderThumbPath};
	for (const FString* TexPath : TexturePaths)
	{
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 UI texture resolved: %s"), **TexPath),
		                 Helper->ResolveTexture(**TexPath));
	}

	// Confirm retired v0.1.x UI textures were removed by ARCH-006
	static const TCHAR* const RetiredUiPackages[] = {
	    TEXT("/Game/UI/Textures/HUD/Icon_Clock_Pause"), TEXT("/Game/UI/Textures/HUD/Icon_Clock_Normal"),
	    TEXT("/Game/UI/Textures/HUD/Icon_Clock_Fast"),  TEXT("/Game/UI/Textures/HUD/Icon_Clock_Fastest"),
	    TEXT("/Game/UI/Textures/HUD/Icon_Menu"),        TEXT("/Game/UI/Textures/Panels/CompassBase"),
	    TEXT("/Game/UI/Textures/Panels/CompassNeedle"), TEXT("/Game/UI/Textures/Panels/Cursor_CameraDrag")};
	for (const TCHAR* RetiredPkg : RetiredUiPackages)
	{
		Test.TestFalse(FString::Printf(TEXT("T-ENG-15 Retired v0.1.x UI texture absent: %s"), RetiredPkg),
		               FPackageName::DoesPackageExist(RetiredPkg));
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
void VerifyPauseToggleOnVfxCompsT15(FAutomationTestBase& Test, UMurimTimeWeatherSubsystem* TW,
                                    UNiagaraComponent* const (&BoundComps)[8], bool bPause)
{
	const FNiagaraVariable SimSpeedVar(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SimulationSpeed);
	TW->SetPaused(bPause);
	TW->Tick(0.05f);
	const float PausedWindTime = TW->GetMpcParameterSnapshot().WindTime;
	Test.TestEqual(bPause ? TEXT("T-ENG-15 MPC.SimulationPaused == 1.0 on pause")
	                      : TEXT("T-ENG-15 MPC.SimulationPaused == 0.0 after unpause"),
	               TW->GetMpcParameterSnapshot().SimulationPaused, bPause ? 1.0f : 0.0f);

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
			Test.TestEqual(FString::Printf(TEXT("T-ENG-15 Comp[%d] User.SimulationSpeed == 0 on pause"), Idx), SimSpeed,
			               0.0f);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] IsPaused == true on pause"), Idx), Comp->IsPaused());
			Test.TestEqual(FString::Printf(TEXT("T-ENG-15 Comp[%d] CustomTimeDilation == 0 on pause"), Idx),
			               Comp->GetCustomTimeDilation(), 0.0f);
		}
		else
		{
			Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] User.SimulationSpeed > 0 after unpause"), Idx),
			              SimSpeed > 0.0f);
			Test.TestFalse(FString::Printf(TEXT("T-ENG-15 Comp[%d] unpaused after unpause"), Idx), Comp->IsPaused());
			Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Comp[%d] CustomTimeDilation > 0 after unpause"), Idx),
			              Comp->GetCustomTimeDilation() > 0.0f);
		}
	}

	for (int32 Step = 0; Step < 20; ++Step)
	{
		TW->Tick(0.05f);
	}
	if (bPause)
	{
		Test.TestEqual(TEXT("T-ENG-15 MPC.WindTime frozen across paused ticks"), TW->GetMpcParameterSnapshot().WindTime,
		               PausedWindTime);
	}
	else
	{
		Test.TestTrue(TEXT("T-ENG-15 MPC.WindTime resumes after unpause"),
		              TW->GetMpcParameterSnapshot().WindTime > PausedWindTime);
	}
}

void VerifyEightVfxBindingsAndPauseFreezeT15(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
{
	const FName OutdoorVfxTags[8] = {MurimSceneTags::ValleyMistVfx,    MurimSceneTags::RainVfx,
	                                 MurimSceneTags::SnowVfx,          MurimSceneTags::AutumnLeavesVfx,
	                                 MurimSceneTags::BlossomPetalsVfx, MurimSceneTags::SunlitMotesVfx,
	                                 MurimSceneTags::FirefliesVfx,     MurimSceneTags::WindGustVfx};

	TArray<UNiagaraComponent*> BoundComps;
	for (int32 Idx = 0; Idx < 8; ++Idx)
	{
		UNiagaraComponent* Comp = Refs.TW->GetBoundVfxComponent(OutdoorVfxTags[Idx]);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 Bound Niagara actor [%s]"), *OutdoorVfxTags[Idx].ToString()),
		                 Comp);
		if (Comp)
		{
			Test.TestNotNull(
			    FString::Printf(TEXT("T-ENG-15 Niagara asset non-null [%s]"), *OutdoorVfxTags[Idx].ToString()),
			    Comp->GetAsset());
			BoundComps.Add(Comp);
		}
	}

	// Verify urban flame systems (NS_HearthFlame + NS_BeaconFlame -> all 10 Niagara systems)
	int32 HearthCount = 0;
	int32 BeaconCount = 0;
	for (TActorIterator<ANiagaraActor> It(Refs.World); It; ++It)
	{
		const ANiagaraActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		UNiagaraComponent* Nc = Actor->GetNiagaraComponent();
		if (Actor->ActorHasTag(MurimSceneTags::HearthFlameVfx))
		{
			++HearthCount;
			Test.TestNotNull(TEXT("T-ENG-15 HearthFlame Niagara asset non-null"), Nc ? Nc->GetAsset() : nullptr);
			if (Nc)
			{
				BoundComps.Add(Nc);
			}
		}
		else if (Actor->ActorHasTag(MurimSceneTags::BeaconFlameVfx))
		{
			++BeaconCount;
			Test.TestNotNull(TEXT("T-ENG-15 BeaconFlame Niagara asset non-null"), Nc ? Nc->GetAsset() : nullptr);
			if (Nc)
			{
				BoundComps.Add(Nc);
			}
		}
	}
	Test.TestTrue(TEXT("T-ENG-15 At least 1 MurimHearthFlameVfx actor bound"), HearthCount >= 1);
	Test.TestTrue(TEXT("T-ENG-15 Signal BeaconFlameVfx actor bound"), BeaconCount >= 1);
	Test.TestNotNull(TEXT("T-ENG-15 MurimCanopyShafts actor resolved"), Refs.TW->GetBoundCanopyShaftsActor());

	Refs.TW->ForceClockState(1, EMurimSeason::Spring, 2, 18000);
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

	// Verify active mid-motion door freezes cleanly under simulation pause
	const TArray<AMurimDoorActor*> Doors = Refs.DoorRegistry->GetRegisteredDoors();
	Test.TestTrue(TEXT("T-ENG-15 Doors registered >= 240"), Doors.Num() >= 240);
	AMurimDoorActor* SampleDoor = Doors.Num() > 0 ? Doors[0] : nullptr;
	if (SampleDoor)
	{
		SampleDoor->ToggleDoor(Refs.GhostCamera);
		Refs.DoorRegistry->StepAllDoors(0.15f, false, Refs.GhostCamera, 18.0);
		const double OpenBeforePause = SampleDoor->GetDoorModel().GetOpenAmount01();
		Refs.DoorRegistry->StepAllDoors(0.50f, true, Refs.GhostCamera, 18.0);
		Test.TestTrue(TEXT("T-ENG-15 Active door OpenAmount01 frozen while paused"),
		              FMath::IsNearlyEqual(SampleDoor->GetDoorModel().GetOpenAmount01(), OpenBeforePause, 1e-6));
		Refs.DoorRegistry->ResetAllDoorsToClosed();
	}

	// Verify Pause freeze across all 10 Niagara systems + MPC.WindTime (which drives water & lantern flicker)
	UNiagaraComponent* OutdoorArr[8] = {};
	for (int32 Idx = 0; Idx < 8; ++Idx)
	{
		OutdoorArr[Idx] = Refs.TW->GetBoundVfxComponent(OutdoorVfxTags[Idx]);
	}
	VerifyPauseToggleOnVfxCompsT15(Test, Refs.TW, OutdoorArr, true);
	for (UNiagaraComponent* Comp : BoundComps)
	{
		if (Comp)
		{
			const float Speed = Comp->GetOverrideParameters().GetParameterValue<float>(
			    FNiagaraVariable(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SimulationSpeed));
			Test.TestTrue(FString::Printf(TEXT("T-ENG-15 SimulationSpeed == 0.0 paused on %s"), *Comp->GetName()),
			              FMath::IsNearlyEqual(Speed, 0.0f, 1e-3f));
		}
	}
	VerifyPauseToggleOnVfxCompsT15(Test, Refs.TW, OutdoorArr, false);
}

void VerifySJLocalSourcesPauseFreezeT15(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
{
	static const TCHAR* const LocalSourcePaths[8] = {MurimAssetPaths::SJFloatersVfx, MurimAssetPaths::SJChimneyVfx,
	                                                 MurimAssetPaths::SJCookingVfx,  MurimAssetPaths::SJIncenseVfx,
	                                                 MurimAssetPaths::SJDustVfx,     MurimAssetPaths::SJDripVfx,
	                                                 MurimAssetPaths::SJDrainVfx,    MurimAssetPaths::SJSplashVfx};
	for (const TCHAR* AssetPath : LocalSourcePaths)
	{
		UNiagaraSystem* Sys = LoadObject<UNiagaraSystem>(nullptr, AssetPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-15 Loaded local source %s"), AssetPath), Sys);
	}

	Refs.TW->SetPaused(false);
	for (int32 Step = 0; Step < 10; ++Step)
	{
		Refs.TW->Tick(0.05f);
	}
	const double LivePhase = Refs.TW->GetMotionSnapshot().PhaseSec;
	Refs.TW->SetPaused(true);
	for (int32 Step = 0; Step < 10; ++Step)
	{
		Refs.TW->Tick(0.05f);
	}
	Test.TestTrue(TEXT("T-ENG-15 MPC_SJMotion PhaseSec freezes under pause"),
	              FMath::IsNearlyEqual(Refs.TW->GetMotionSnapshot().PhaseSec, LivePhase, 1e-6));

	int32 LocalVfxCount = 0;
	int32 TotalLocalSites = 0;
	TSet<FString> DistrictKindPairs;
	TMap<int32, int32> SitesByDistrict;
	for (TActorIterator<ANiagaraActor> It(Refs.World); It; ++It)
	{
		const ANiagaraActor* Actor = *It;
		UNiagaraComponent* Nc = Actor ? Actor->GetNiagaraComponent() : nullptr;
		const UNiagaraSystem* Asset = Nc ? Nc->GetAsset() : nullptr;
		if (!Asset || !Asset->GetName().StartsWith(TEXT("NS_SJ_")))
		{
			continue;
		}
		++LocalVfxCount;
		const TArray<FVector> SiteLocs =
		    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(Nc, MurimNiagaraParams::SourceLocations);
		TotalLocalSites += SiteLocs.Num();
		for (int32 D = 1; D <= 6; ++D)
		{
			const FName DTag(*FString::Printf(TEXT("D%d"), D));
			if (Actor->ActorHasTag(DTag))
			{
				DistrictKindPairs.Add(FString::Printf(TEXT("%s_D%d"), *Asset->GetName(), D));
				SitesByDistrict.FindOrAdd(D) += SiteLocs.Num();
			}
		}
		const float Speed = Nc->GetOverrideParameters().GetParameterValue<float>(
		    FNiagaraVariable(FNiagaraTypeDefinition::GetFloatDef(), MurimNiagaraParams::SimulationSpeed));
		Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Local source %s frozen on pause"), *Asset->GetName()),
		              Nc->IsPaused() || FMath::IsNearlyEqual(Speed, 0.0f, 1e-3f));
	}
	Test.TestTrue(FString::Printf(TEXT("T-ENG-15 Batched GPU NS_SJ_* components <= 48 (got %d)"), LocalVfxCount),
	              LocalVfxCount > 0 && LocalVfxCount <= MurimConfigLimits::MaxBatchedDistrictLocalVfx);
	Test.TestEqual(TEXT("T-ENG-15 At most 1 NS_SJ_* component per (district, kind)"), DistrictKindPairs.Num(),
	               LocalVfxCount);
	Test.TestTrue(
	    FString::Printf(TEXT("T-ENG-15 GPU NS_SJ_* batches drive >= 180 active sites (got %d)"), TotalLocalSites),
	    TotalLocalSites >= 180);
	for (int32 D = 1; D <= 6; ++D)
	{
		Test.TestTrue(FString::Printf(TEXT("T-ENG-15 District D%d drives >= 2 simultaneous local sites (got %d)"), D,
		                              SitesByDistrict.FindRef(D)),
		              SitesByDistrict.FindRef(D) >= 2);
	}
	Refs.TW->SetPaused(false);
	for (int32 Step = 0; Step < 10; ++Step)
	{
		Refs.TW->Tick(0.05f);
	}
	Test.TestTrue(TEXT("T-ENG-15 MPC_SJMotion PhaseSec resumes after unpause"),
	              Refs.TW->GetMotionSnapshot().PhaseSec != LivePhase);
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
	Test.TestTrue(TEXT("T-ENG-17 L_Shuangjin contains ASkyLight"), SkyLightCount >= 1);
	Test.TestTrue(TEXT("T-ENG-17 SkyLight bRealTimeCapture == true"), bRealTimeCapture);

	int32 PpvCount = 0;
	bool bZeroColorGradingLut = false;
	bool bUnboundEnabled = false;
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		const APostProcessVolume* Ppv = *It;
		if (!Ppv)
		{
			continue;
		}
		++PpvCount;
		if (Ppv->bUnbound && Ppv->bEnabled)
		{
			bUnboundEnabled = true;
		}
		if (Ppv->Settings.bOverride_ColorGradingIntensity &&
		    FMath::IsNearlyEqual(Ppv->Settings.ColorGradingIntensity, 0.0f, 1e-4f))
		{
			bZeroColorGradingLut = true;
		}
	}
	Test.TestTrue(TEXT("T-ENG-17 L_Shuangjin contains APostProcessVolume"), PpvCount >= 1);
	Test.TestTrue(TEXT("T-ENG-17 PostProcessVolume unbound and enabled"), bUnboundEnabled);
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
	const FIntProperty* TileProp =
	    FindFProperty<FIntProperty>(URuntimeVirtualTexture::StaticClass(), TEXT("TileCount"));
	const int32 RawTileCount = TileProp ? TileProp->GetPropertyValue_InContainer(Rvt) : -1;
	Test.TestEqual(FString::Printf(TEXT("T-ENG-17 %s TileCount == %d"), AssetPath, ExpectedTileCountLog2), RawTileCount,
	               ExpectedTileCountLog2);
	Test.TestEqual(FString::Printf(TEXT("T-ENG-17 %s GetTileCount() == %d"), AssetPath, 1 << ExpectedTileCountLog2),
	               Rvt->GetTileCount(), 1 << ExpectedTileCountLog2);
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
	    TEXT("/Game/Environment/Assets/Debris/SM_Debris_CobbleScatter_01.SM_Debris_CobbleScatter_01"),
	    // Shuangjin v0.2.1 (SJ021) Nanite ON meshes: Streets, Kits, Waterfront, Landmarks
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D1_Connections.SM_Street_D1_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D2_Connections.SM_Street_D2_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D3_Connections.SM_Street_D3_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D4_Connections.SM_Street_D4_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D5_Connections.SM_Street_D5_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D6_Connections.SM_Street_D6_Connections"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D1_01.SM_Kit_D1_01"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D2_01.SM_Kit_D2_01"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D3_01.SM_Kit_D3_01"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D4_01.SM_Kit_D4_01"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D5_01.SM_Kit_D5_01"),
	    TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D6_01.SM_Kit_D6_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_StoneArch_01.SM_Port_StoneArch_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_TimberBridge_01.SM_Port_TimberBridge_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_FreightPier_01.SM_Port_FreightPier_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_Landing_01.SM_Port_Landing_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_Embankment_01.SM_Port_Embankment_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_WaterStair_01.SM_Port_WaterStair_01"),
	    TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_BoatShed_01.SM_Port_BoatShed_01"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_BlackMarketDen_Ext.SM_Landmark_BlackMarketDen_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_BlackMarketDen_Int.SM_Landmark_BlackMarketDen_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CanalWarehouse_Ext.SM_Landmark_CanalWarehouse_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CanalWarehouse_Int.SM_Landmark_CanalWarehouse_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_PortGuildhall_Ext.SM_Landmark_PortGuildhall_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_PortGuildhall_Int.SM_Landmark_PortGuildhall_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Ext.SM_Landmark_CustomsHouse_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Int.SM_Landmark_CustomsHouse_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Ext.SM_Landmark_GrandTeahouse_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.SM_Landmark_GrandTeahouse_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_MartialHall_Ext.SM_Landmark_MartialHall_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_MartialHall_Int.SM_Landmark_MartialHall_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_HarborShrine_Ext.SM_Landmark_HarborShrine_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_HarborShrine_Int.SM_Landmark_HarborShrine_Int"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_SignalTower_Ext.SM_Landmark_SignalTower_Ext"),
	    TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_SignalTower_Int.SM_Landmark_SignalTower_Int"),
	    // Shuangjin v0.2.2/v0.2.12/v0.2.13/v0.2.14/v0.2.16 (SJ0216) ART-033 rigid Nanite ON connectives
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_Paifang_01.SM_Conn_Paifang_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_Paifang_07.SM_Conn_Paifang_07"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CourtyardWall_01.SM_Conn_CourtyardWall_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_01.SM_Conn_MarketArcade_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_09.SM_Conn_MarketArcade_09"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_10.SM_Conn_MarketArcade_10"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_11.SM_Conn_MarketArcade_11"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_01.SM_Conn_MasonryRetain_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_11.SM_Conn_MasonryRetain_11"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_12.SM_Conn_MasonryRetain_12"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CivicFocal_01.SM_Conn_CivicFocal_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CivicFocal_13.SM_Conn_CivicFocal_13")};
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
	    TEXT("/Game/VFX/SM_RidgeCloudBank_01.SM_RidgeCloudBank_01"),
	    // Shuangjin v0.2.1/v0.2.2 Nanite OFF meshes: Water, Doors, OpenStorefronts, Interiors, Props, Vessels,
	    // Lighting, Details, OverheadSpan
	    TEXT("/Game/Environment/Shuangjin/Ground/SM_YunchuanDeltaHorizon.SM_YunchuanDeltaHorizon"),
	    TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinEstuaryWater.SM_ShuangjinEstuaryWater"),
	    TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinCanalNetwork.SM_ShuangjinCanalNetwork"),
	    TEXT("/Game/Environment/Shuangjin/Water/SM_LanternWard_Skyline.SM_LanternWard_Skyline"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_SingleHinged_01.SM_Door_SingleHinged_01"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_DoubleHinged_01.SM_Door_DoubleHinged_01"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_SlidingLattice_01.SM_Door_SlidingLattice_01"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_CourtyardGate_01.SM_Door_CourtyardGate_01"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Storefront_ArcadeBay_01.SM_Storefront_ArcadeBay_01"),
	    TEXT("/Game/Environment/Shuangjin/Doors/SM_Storefront_FoldedShutter_01.SM_Storefront_FoldedShutter_01"),
	    TEXT("/Game/Environment/Shuangjin/Interiors/SM_Int_Furniture_01.SM_Int_Furniture_01"),
	    TEXT("/Game/Environment/Shuangjin/Interiors/SM_Int_Decor_01.SM_Int_Decor_01"),
	    TEXT("/Game/Environment/Shuangjin/Props/SM_Trade_Stall_01.SM_Trade_Stall_01"),
	    TEXT("/Game/Environment/Shuangjin/Props/SM_Trade_Goods_01.SM_Trade_Goods_01"),
	    TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Junk_01.SM_Vessel_Junk_01"),
	    TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Sampan_01.SM_Vessel_Sampan_01"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_StreetLantern_01.SM_Light_StreetLantern_01"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_LanternGarland_01.SM_Light_LanternGarland_01"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_InteriorLamp_01.SM_Light_InteriorLamp_01"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_HearthEmbers_01.SM_Light_HearthEmbers_01"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_SignalBeacon_01.SM_Light_SignalBeacon_01"),
	    TEXT("/Game/Environment/Shuangjin/Details/SM_Trace_Ceramic_01.SM_Trace_Ceramic_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_OverheadSpan_01.SM_Conn_OverheadSpan_01"),
	    TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_OverheadSpan_13.SM_Conn_OverheadSpan_13")};
	auto CheckMeshNanite = [&Test](const TCHAR* MeshPath, bool bExpectedNanite)
	{
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-17 Loaded mesh %s"), MeshPath), Mesh);
		if (Mesh)
		{
#if WITH_EDITORONLY_DATA
			Test.TestEqual(FString::Printf(TEXT("T-ENG-17 NaniteSettings.bEnabled == %s on %s"),
			                               bExpectedNanite ? TEXT("true") : TEXT("false"), MeshPath),
			               static_cast<bool>(Mesh->GetNaniteSettings().bEnabled), bExpectedNanite);
#else
			Test.TestEqual(FString::Printf(TEXT("T-ENG-17 HasValidNaniteData() == %s on %s"),
			                               bExpectedNanite ? TEXT("true") : TEXT("false"), MeshPath),
			               Mesh->HasValidNaniteData(), bExpectedNanite);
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
			Test.TestFalse(FString::Printf(TEXT("T-ENG-17 Landscape Nanite OFF on %s"), *Actor->GetName()),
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
	IAssetRegistry& AssetRegistry =
	    FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
	AssetRegistry.ScanPathsSynchronous({TEXT("/Game/Core"), TEXT("/Game/VFX"), TEXT("/Game/Environment")}, false);

	FARFilter Filter;
	Filter.PackagePaths.Add(FName(TEXT("/Game/Core")));
	Filter.PackagePaths.Add(FName(TEXT("/Game/VFX")));
	Filter.PackagePaths.Add(FName(TEXT("/Game/Environment")));
	Filter.bRecursivePaths = true;
	Filter.ClassPaths.Add(UMaterial::StaticClass()->GetClassPathName());
	Filter.ClassPaths.Add(UMaterialFunction::StaticClass()->GetClassPathName());

	TArray<FAssetData> Assets;
	AssetRegistry.GetAssets(Filter, Assets);
	Test.TestTrue(TEXT("T-ENG-17 Audited materials/functions under /Game/{Core,VFX,Environment} > 0"),
	              Assets.Num() > 0);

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
		Test.TestFalse(FString::Printf(TEXT("T-ENG-17 Zero MaterialExpressionTime in %s"), *Data.GetObjectPathString()),
		               bHasTimeNode);
	}
}
#endif

struct FMurimTextureAuditSpecT16
{
	const TCHAR* AssetPath;
	TextureCompressionSettings Compression;
	bool bSrgb;
	TextureAddress AddressX;
	TextureAddress AddressY;
	TextureGroup Group;
	bool bRequireAlphaChannel;
};

struct FMurimPbrTripletSpecT16
{
	const TCHAR* Folder;
	const TCHAR* Stem;
	TextureAddress AddressX;
	TextureAddress AddressY;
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
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s CompressionSettings"), Spec.AssetPath),
	               static_cast<uint8>(Tex->CompressionSettings.GetValue()), static_cast<uint8>(Spec.Compression));
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s SRGB"), Spec.AssetPath), static_cast<bool>(Tex->SRGB), Spec.bSrgb);
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s AddressX"), Spec.AssetPath),
	               static_cast<uint8>(Tex->GetTextureAddressX()), static_cast<uint8>(Spec.AddressX));
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s AddressY"), Spec.AssetPath),
	               static_cast<uint8>(Tex->GetTextureAddressY()), static_cast<uint8>(Spec.AddressY));
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s LODGroup"), Spec.AssetPath),
	               static_cast<uint8>(Tex->LODGroup.GetValue()), static_cast<uint8>(Spec.Group));
#if WITH_EDITORONLY_DATA
	if (Spec.bRequireAlphaChannel)
	{
		Test.TestFalse(FString::Printf(TEXT("T-ENG-16 %s CompressionNoAlpha == false"), Spec.AssetPath),
		               static_cast<bool>(Tex->CompressionNoAlpha));
	}
#endif
}

void VerifyRestagedTexturesT16(FAutomationTestBase& Test)
{
	static const FMurimPbrTripletSpecT16 Triplets[] = {
	    {TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Meadow"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Bench"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Rock"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Woodland"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Ground"), TEXT("T_Ground_Streambed"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Deciduous"), TA_Wrap, TA_Wrap, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Pine"), TA_Wrap, TA_Wrap, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Bamboo"), TA_Wrap, TA_Wrap, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Bark_Willow"), TA_Wrap, TA_Wrap, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Deciduous"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Pine"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Bamboo"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Leaf_Willow"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Groundcover_Atlas"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Foliage"), TEXT("T_Wildflower_Atlas"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Rocks"), TEXT("T_Rock_Mountain"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Assets/Debris"), TEXT("T_Woodland_Debris"), TA_Clamp, TA_Clamp, false},
	    {TEXT("/Game/Environment/Assets/Aquatic"), TEXT("T_Aquatic_Flora"), TA_Clamp, TA_Clamp, false}};
	for (const FMurimPbrTripletSpecT16& Triplet : Triplets)
	{
		const FString DPath = FString::Printf(TEXT("%s/%s_D.%s_D"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		const FString NPath = FString::Printf(TEXT("%s/%s_N.%s_N"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		const FString OPath = FString::Printf(TEXT("%s/%s_ORM.%s_ORM"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		VerifySingleTextureAuditT16(Test, {*DPath, TC_Default, true, Triplet.AddressX, Triplet.AddressY,
		                                   TEXTUREGROUP_World, Triplet.bPreserveDiffuseAlpha});
		VerifySingleTextureAuditT16(
		    Test, {*NPath, TC_Normalmap, false, Triplet.AddressX, Triplet.AddressY, TEXTUREGROUP_World, false});
		VerifySingleTextureAuditT16(
		    Test, {*OPath, TC_Masks, false, Triplet.AddressX, Triplet.AddressY, TEXTUREGROUP_World, false});
	}

	// Confirm retired v0.1.3 T_Bamboo_CulmLeaf_* assets are absent (PC-03 / DEC-064)
	static const TCHAR* const RetiredBambooPackages[] = {
	    TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_D"),
	    TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_N"),
	    TEXT("/Game/Environment/Assets/Foliage/T_Bamboo_CulmLeaf_ORM")};
	for (const TCHAR* RetiredPkg : RetiredBambooPackages)
	{
		Test.TestFalse(FString::Printf(TEXT("T-ENG-16 Retired asset absent: %s"), RetiredPkg),
		               FPackageName::DoesPackageExist(RetiredPkg));
	}

	static const TCHAR* const ShuangjinTextures[] = {
	    TEXT("/Game/Core/T_Shuangjin_Mask_InteriorDry.T_Shuangjin_Mask_InteriorDry"),
	    TEXT("/Game/Materials/Shuangjin/T_Shuangjin_Mask_InteriorDry.T_Shuangjin_Mask_InteriorDry"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_H16.T_Shuangjin_H16"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_WharfTimber.T_Shuangjin_Mask_WharfTimber"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_CanalFlagstone.T_Shuangjin_Mask_CanalFlagstone"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_CivicPlinth.T_Shuangjin_Mask_CivicPlinth"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_TeahouseStone.T_Shuangjin_Mask_TeahouseStone"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_TerraceAlley.T_Shuangjin_Mask_TerraceAlley"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_ShrineHeadland.T_Shuangjin_Mask_ShrineHeadland"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_Flow.T_Shuangjin_Mask_Flow"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_Cavity.T_Shuangjin_Mask_Cavity"),
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_Puddle.T_Shuangjin_Mask_Puddle"),
	    TEXT("/Game/Environment/Shuangjin/Water/T_Shuangjin_WaterFlowMap.T_Shuangjin_WaterFlowMap"),
	    TEXT("/Game/Environment/Shuangjin/Water/T_LanternWard_Glow_MSK.T_LanternWard_Glow_MSK"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/T_Light_LanternEmissive_MSK.T_Light_LanternEmissive_MSK"),
	    TEXT("/Game/Environment/Shuangjin/Lighting/T_VFX_FlameFlipbook_D.T_VFX_FlameFlipbook_D"),
	    TEXT("/Game/Environment/Assets/Water/T_Water_Flow_N.T_Water_Flow_N"),
	    TEXT("/Game/Environment/Assets/Water/T_Water_RippleDetail_N.T_Water_RippleDetail_N"),
	    TEXT("/Game/Environment/Assets/Water/T_Water_BankFrost_D.T_Water_BankFrost_D"),
	    TEXT("/Game/Environment/Assets/Water/T_Water_BankFrost_ORM.T_Water_BankFrost_ORM"),
	    TEXT("/Game/Environment/Assets/Water/T_Water_BoulderFoam_D.T_Water_BoulderFoam_D"),
	    TEXT("/Game/Core/T_Weather_SnowBreakup_ORM.T_Weather_SnowBreakup_ORM"),
	    TEXT("/Game/Core/T_Weather_PuddleNoise_ORM.T_Weather_PuddleNoise_ORM"),
	    TEXT("/Game/Core/T_Weather_SnowSparkle_N.T_Weather_SnowSparkle_N"),
	    TEXT("/Game/VFX/T_VFX_WaterRipple_N.T_VFX_WaterRipple_N")};
	for (const TCHAR* AssetPath : ShuangjinTextures)
	{
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded Shuangjin extra texture %s"), AssetPath),
		                 LoadObject<UTexture2D>(nullptr, AssetPath));
	}

	// Audit Shuangjin Dry Mask exact compression & filtering invariants (preserved /Game/Core + -SJCitySurfaces /Game/Materials/Shuangjin)
	static const TCHAR* const DryMaskPaths[] = {
	    TEXT("/Game/Core/T_Shuangjin_Mask_InteriorDry.T_Shuangjin_Mask_InteriorDry"),
	    TEXT("/Game/Materials/Shuangjin/T_Shuangjin_Mask_InteriorDry.T_Shuangjin_Mask_InteriorDry")};
	for (const TCHAR* DryPath : DryMaskPaths)
	{
		if (const UTexture2D* DryTex = LoadObject<UTexture2D>(nullptr, DryPath))
		{
			Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s Compression == VectorDisplacementmap"), DryPath),
			               static_cast<uint8>(DryTex->CompressionSettings.GetValue()),
			               static_cast<uint8>(TC_VectorDisplacementmap));
			Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s Filter == Nearest"), DryPath),
			               static_cast<uint8>(DryTex->Filter.GetValue()), static_cast<uint8>(TF_Nearest));
			Test.TestFalse(FString::Printf(TEXT("T-ENG-16 %s SRGB == false"), DryPath),
			               static_cast<bool>(DryTex->SRGB));
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s NeverStream == true"), DryPath),
			              static_cast<bool>(DryTex->NeverStream));
		}
	}

	// Audit all Shuangjin PBR triplets (ground, architecture, waterfront, doors, landmarks, interiors, props, lighting,
	// vista)
	static const FMurimPbrTripletSpecT16 ShuangjinTriplets[] = {
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_WharfDirt"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_CanalFlagstone"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_CivicSlate"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_TeahousePaver"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_TerraceCobble"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Ground"), TEXT("T_ShuangjinGround_ShrineStone"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_TimberWeathered"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_TimberLacquered"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_PlasterLimewash"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_RoofClayTile"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_StoneAshlar"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_PaleShrineStone"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_SongJoineryTrim"), TA_Wrap, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture"), TEXT("T_Arch_LatticeScreen"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront"), TEXT("T_Waterfront_WharfTimber"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront"), TEXT("T_Waterfront_CanalMasonry"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Doors"), TEXT("T_Door_HardwareTrim"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks"), TEXT("T_Landmark_CarvedRelief"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks"), TEXT("T_Landmark_CenterpieceProps"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Interiors"), TEXT("T_Interior_FurnitureWood"), TA_Wrap, TA_Wrap, true},
	    {TEXT("/Game/Environment/Shuangjin/Interiors"), TEXT("T_Interior_TextilesCeramics"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Props"), TEXT("T_Props_VesselsCanvas"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Props"), TEXT("T_Props_StreetDressing"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Lighting"), TEXT("T_Light_LanternFixtures"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Water"), TEXT("T_LanternWard_Vista"), TA_Clamp, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives"), TEXT("T_SJ_ConnectiveStone"), TA_Wrap, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives"), TEXT("T_SJ_WeatheredPlaster"), TA_Wrap, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives"), TEXT("T_SJ_BazaarCloth"), TA_Wrap, TA_Clamp, true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives"), TEXT("T_SJ_CurvedFlagstone"), TA_Wrap, TA_Wrap, true}};
	for (const FMurimPbrTripletSpecT16& Triplet : ShuangjinTriplets)
	{
		const FString DPath = FString::Printf(TEXT("%s/%s_D.%s_D"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		const FString NPath = FString::Printf(TEXT("%s/%s_N.%s_N"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		const FString OPath = FString::Printf(TEXT("%s/%s_ORM.%s_ORM"), Triplet.Folder, Triplet.Stem, Triplet.Stem);
		VerifySingleTextureAuditT16(Test, {*DPath, TC_Default, true, Triplet.AddressX, Triplet.AddressY,
		                                   TEXTUREGROUP_World, Triplet.bPreserveDiffuseAlpha});
		VerifySingleTextureAuditT16(
		    Test, {*NPath, TC_Normalmap, false, Triplet.AddressX, Triplet.AddressY, TEXTUREGROUP_World, false});
		VerifySingleTextureAuditT16(
		    Test, {*OPath, TC_Masks, false, Triplet.AddressX, Triplet.AddressY, TEXTUREGROUP_World, false});
	}

	// Audit SJ022 T_Shuangjin_Mask_PavingExclude (1009x1009, Grayscale, Nearest, Clamp, sRGB off, NoMipmaps)
	const UTexture2D* PavingExcludeTex = LoadObject<UTexture2D>(
	    nullptr,
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_PavingExclude.T_Shuangjin_Mask_PavingExclude"));
	Test.TestNotNull(TEXT("T-ENG-16 Loaded T_Shuangjin_Mask_PavingExclude"), PavingExcludeTex);
	if (PavingExcludeTex)
	{
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude Compression == Grayscale"),
		               static_cast<uint8>(PavingExcludeTex->CompressionSettings.GetValue()),
		               static_cast<uint8>(TC_Grayscale));
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude Filter == Nearest"),
		               static_cast<uint8>(PavingExcludeTex->Filter.GetValue()), static_cast<uint8>(TF_Nearest));
		Test.TestFalse(TEXT("T-ENG-16 Mask_PavingExclude SRGB == false"), static_cast<bool>(PavingExcludeTex->SRGB));
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude AddressX == Clamp"),
		               static_cast<uint8>(PavingExcludeTex->GetTextureAddressX()), static_cast<uint8>(TA_Clamp));
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude AddressY == Clamp"),
		               static_cast<uint8>(PavingExcludeTex->GetTextureAddressY()), static_cast<uint8>(TA_Clamp));
#if WITH_EDITORONLY_DATA
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude SizeX == 1009"),
		               static_cast<int32>(PavingExcludeTex->Source.GetSizeX()), 1009);
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude SizeY == 1009"),
		               static_cast<int32>(PavingExcludeTex->Source.GetSizeY()), 1009);
		Test.TestEqual(TEXT("T-ENG-16 Mask_PavingExclude MipGen == NoMipmaps"),
		               static_cast<uint8>(PavingExcludeTex->MipGenSettings.GetValue()),
		               static_cast<uint8>(TMGS_NoMipmaps));
#endif
	}
}

void VerifyUncroppedWaterMeshesT16(FAutomationTestBase& Test)
{
	for (const TCHAR* WaterMeshPath :
	     {TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinEstuaryWater.SM_ShuangjinEstuaryWater"),
	      TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinCanalNetwork.SM_ShuangjinCanalNetwork")})
	{
		UStaticMesh* WaterMesh = LoadObject<UStaticMesh>(nullptr, WaterMeshPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), WaterMeshPath), WaterMesh);
		if (WaterMesh)
		{
			FinishIntegrationStaticMeshCompilation(WaterMesh);
			const FVector Ext = WaterMesh->GetBounds().BoxExtent;
			const double SpanCm = FMath::Max(Ext.X, Ext.Y) * 2.0;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s XY span >= 17000 cm (got %.1f)"), WaterMeshPath, SpanCm),
			              SpanCm >= 17000.0);
#if WITH_EDITORONLY_DATA
			Test.TestFalse(FString::Printf(TEXT("T-ENG-16 %s Nanite OFF"), WaterMeshPath),
			               static_cast<bool>(WaterMesh->GetNaniteSettings().bEnabled));
#endif
		}
	}

	for (const TCHAR* WaterMiPath :
	     {TEXT("/Game/Environment/Shuangjin/Water/MI_Water_ShuangjinEstuary.MI_Water_ShuangjinEstuary"),
	      TEXT("/Game/Environment/Shuangjin/Water/MI_Water_ShuangjinCanal.MI_Water_ShuangjinCanal")})
	{
		UMaterialInterface* WaterMi = LoadObject<UMaterialInterface>(nullptr, WaterMiPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), WaterMiPath), WaterMi);
		if (WaterMi)
		{
			FLinearColor FlowBounds;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s FlowMapBoundsMinMax present"), WaterMiPath),
			              WaterMi->GetVectorParameterValue(FName(TEXT("FlowMapBoundsMinMax")), FlowBounds));
			Test.TestTrue(
			    FString::Printf(TEXT("T-ENG-16 %s FlowMapBoundsMinMax == (-50400,-50400,50400,50400)"), WaterMiPath),
			    FMath::IsNearlyEqual(FlowBounds.R, -50400.0f, 1.0f) &&
			        FMath::IsNearlyEqual(FlowBounds.G, -50400.0f, 1.0f) &&
			        FMath::IsNearlyEqual(FlowBounds.B, 50400.0f, 1.0f) &&
			        FMath::IsNearlyEqual(FlowBounds.A, 50400.0f, 1.0f));
		}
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
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous"), TEXT("CrownAOMin"), 0.40f,
		 0.50f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Deciduous.MI_Foliage_Deciduous"), TEXT("FrontLitSSSMax"),
		 0.0f, 0.08f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow"), TEXT("CrownAOMin"), 0.40f,
		 0.52f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Willow.MI_Foliage_Willow"), TEXT("FrontLitSSSMax"), 0.0f,
		 0.08f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Pine.MI_Foliage_Pine"), TEXT("CrownAOMin"), 0.35f, 0.48f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Pine.MI_Foliage_Pine"), TEXT("FrontLitSSSMax"), 0.0f, 0.08f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo"), TEXT("CrownAOMin"), 0.42f,
		 0.55f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo.MI_Foliage_Bamboo"), TEXT("FrontLitSSSMax"), 0.0f,
		 0.08f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover.MI_Foliage_Groundcover"), TEXT("CrownAOMin"),
		 0.55f, 0.70f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_Groundcover.MI_Foliage_Groundcover"), TEXT("FrontLitSSSMax"),
		 0.0f, 0.08f},
	    {TEXT("/Game/Core/M_MurimWater.M_MurimWater"), TEXT("WaterBaseSpecular"), 0.45f, 0.60f},
	    {TEXT("/Game/Environment/Assets/Water/MI_Water_Stream.MI_Water_Stream"), TEXT("WaterBaseSpecular"), 0.45f,
		 0.60f},
	    {TEXT("/Game/Environment/Assets/Water/MI_Water_Pool.MI_Water_Pool"), TEXT("WaterBaseSpecular"), 0.45f, 0.60f},
	    {TEXT("/Game/Core/M_MurimLandscape.M_MurimLandscape"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
	    {TEXT("/Game/Core/M_MurimRock.M_MurimRock"), TEXT("RockSlopeAlbedoScale"), 0.80f, 0.96f},
	    {TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"), TEXT("RockSlopeAlbedoScale"), 0.80f,
		 0.96f},
	    {TEXT("/Game/Environment/Assets/Ground/MI_HorizonRidge.MI_HorizonRidge"), TEXT("RockSlopeAlbedoScale"), 0.80f,
		 0.96f},
	    {TEXT("/Game/Core/M_MurimGrass.M_MurimGrass"), TEXT("RvtTipBlendWeight"), 0.25f, 0.42f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_GrassTall.MI_Foliage_GrassTall"), TEXT("RvtTipBlendWeight"),
		 0.25f, 0.42f},
	    {TEXT("/Game/Environment/Assets/Foliage/MI_Foliage_ClearingTurf.MI_Foliage_ClearingTurf"),
		 TEXT("RvtTipBlendWeight"), 0.25f, 0.42f}};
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
		Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s.%s in [%.2f, %.2f] (got %.3f)"), Entry.MatPath, Entry.ParamName,
		                              Entry.MinVal, Entry.MaxVal, Val),
		              bFound && Val >= Entry.MinVal - 1e-4f && Val <= Entry.MaxVal + 1e-4f);
	}
}

void VerifySingleBarkInstanceT16(FAutomationTestBase& Test, UMaterialInterface* BarkParent, const TCHAR* MiPath,
                                 const TCHAR* ExpectedStem, bool bExpectWaxyAniso)
{
	UMaterialInterface* Mi = LoadObject<UMaterialInterface>(nullptr, MiPath);
	Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), MiPath), Mi);
	if (!Mi)
	{
		return;
	}
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s BaseMaterial == M_MurimBark"), MiPath), Mi->GetBaseMaterial(),
	               BarkParent ? BarkParent->GetBaseMaterial() : nullptr);
	Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s BLEND_Opaque"), MiPath), static_cast<uint8>(Mi->GetBlendMode()),
	               static_cast<uint8>(EBlendMode::BLEND_Opaque));

	static const TCHAR* const TexParamNames[] = {TEXT("BarkAlbedo"), TEXT("BarkNormal"), TEXT("BarkORM")};
	for (const TCHAR* ParamName : TexParamNames)
	{
		UTexture* BoundTex = nullptr;
		const bool bFound = Mi->GetTextureParameterValue(FName(ParamName), BoundTex) && BoundTex != nullptr;
		Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s %s bound"), MiPath, ParamName), bFound);
		if (bFound)
		{
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s %s matches %s"), MiPath, ParamName, ExpectedStem),
			              BoundTex->GetName().StartsWith(ExpectedStem));
		}
	}

	float UvTiling = 0.0f;
	float WaxyAniso = -1.0f;
	FLinearColor SssTint;
	Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s UVTilingScale > 0"), MiPath),
	              Mi->GetScalarParameterValue(FName(TEXT("UVTilingScale")), UvTiling) && UvTiling > 0.0f);
	Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s WaxyAnisotropy present"), MiPath),
	              Mi->GetScalarParameterValue(FName(TEXT("WaxyAnisotropy")), WaxyAniso) &&
	                  (bExpectWaxyAniso ? (WaxyAniso > 0.0f) : FMath::IsNearlyZero(WaxyAniso, 1e-4f)));
	Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s SubsurfaceTint present"), MiPath),
	              Mi->GetVectorParameterValue(FName(TEXT("SubsurfaceTint")), SssTint));
}

void VerifyBarkMaterialInstancesT16(FAutomationTestBase& Test)
{
	UMaterialInterface* BarkMaster =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimBark.M_MurimBark"));
	Test.TestNotNull(TEXT("T-ENG-16 Loaded M_MurimBark"), BarkMaster);
	if (BarkMaster)
	{
		Test.TestEqual(TEXT("T-ENG-16 M_MurimBark BLEND_Opaque"), static_cast<uint8>(BarkMaster->GetBlendMode()),
		               static_cast<uint8>(EBlendMode::BLEND_Opaque));
	}

	VerifySingleBarkInstanceT16(Test, BarkMaster,
	                            TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous.MI_Bark_Deciduous"),
	                            TEXT("T_Bark_Deciduous"), false);
	VerifySingleBarkInstanceT16(Test, BarkMaster, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Pine.MI_Bark_Pine"),
	                            TEXT("T_Bark_Pine"), false);
	VerifySingleBarkInstanceT16(Test, BarkMaster,
	                            TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Bamboo.MI_Bark_Bamboo"),
	                            TEXT("T_Bark_Bamboo"), true);
	VerifySingleBarkInstanceT16(Test, BarkMaster,
	                            TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Willow.MI_Bark_Willow"),
	                            TEXT("T_Bark_Willow"), false);

	UMaterialInterface* DebrisMi = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Assets/Debris/MI_Debris_Solid.MI_Debris_Solid"));
	Test.TestNotNull(TEXT("T-ENG-16 Loaded MI_Debris_Solid"), DebrisMi);
	UMaterialInterface* RockMi = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"));
	Test.TestNotNull(TEXT("T-ENG-16 Loaded MI_Rock_Mountain"), RockMi);
#if WITH_EDITORONLY_DATA
	if (DebrisMi)
	{
		bool bUseUv0 = false;
		FGuid SwitchGuid;
		Test.TestTrue(TEXT("T-ENG-16 MI_Debris_Solid bUseUV0Mode == true (Clamp atlas)"),
		              DebrisMi->GetStaticSwitchParameterValue(FName(TEXT("bUseUV0Mode")), bUseUv0, SwitchGuid) &&
		                  bUseUv0);
	}
	if (RockMi)
	{
		bool bUseUv0 = true;
		FGuid SwitchGuid;
		Test.TestTrue(TEXT("T-ENG-16 MI_Rock_Mountain bUseUV0Mode == false (Triplanar)"),
		              RockMi->GetStaticSwitchParameterValue(FName(TEXT("bUseUV0Mode")), bUseUv0, SwitchGuid) &&
		                  !bUseUv0);
	}
#endif
}

void VerifySingleMeshSlotAuditT16(FAutomationTestBase& Test, const FMurimMeshSlotAuditT16& Entry,
                                  UMaterialInterface* BarkMaster, UMaterialInterface* FoliageMaster)
{
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Entry.MeshPath);
	Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded mesh %s"), Entry.MeshPath), Mesh);
	if (!Mesh)
	{
		return;
	}
	FinishIntegrationStaticMeshCompilation(Mesh);
	const TArray<FStaticMaterial>& Mats = Mesh->GetStaticMaterials();
	if (Entry.MaxMaterials == 2)
	{
		const FStaticMeshRenderData* RenderData = Mesh->GetRenderData();
		const bool bHasLod0 = RenderData && RenderData->LODResources.Num() > 0;
		Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s has LOD0 render data"), Entry.MeshPath), bHasLod0);
		if (bHasLod0)
		{
			const auto& Sections = RenderData->LODResources[0].Sections;
			Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s active LOD0 section count == 2"), Entry.MeshPath),
			               Sections.Num(), 2);
			UMaterialInterface* BarkBound = nullptr;
			UMaterialInterface* FoliageBound = nullptr;
			for (const FStaticMeshSection& Sec : Sections)
			{
				UMaterialInterface* SecMat =
				    Mats.IsValidIndex(Sec.MaterialIndex) ? Mats[Sec.MaterialIndex].MaterialInterface.Get() : nullptr;
				if (SecMat && BarkMaster && SecMat->GetBaseMaterial() == BarkMaster->GetBaseMaterial())
				{
					BarkBound = SecMat;
				}
				else if (SecMat && FoliageMaster && SecMat->GetBaseMaterial() == FoliageMaster->GetBaseMaterial())
				{
					FoliageBound = SecMat;
				}
			}
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s LOD0 binds BLEND_Opaque M_MurimBark"), Entry.MeshPath),
			              BarkBound && BarkBound->GetBlendMode() == EBlendMode::BLEND_Opaque);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s LOD0 binds BLEND_Masked M_MurimFoliage"), Entry.MeshPath),
			              FoliageBound && FoliageBound->GetBlendMode() == EBlendMode::BLEND_Masked);
		}
	}
	else
	{
		Test.TestEqual(
		    FString::Printf(TEXT("T-ENG-16 %s material slot count == %d"), Entry.MeshPath, Entry.MaxMaterials),
		    Mats.Num(), Entry.MaxMaterials);
	}
	for (int32 SlotIdx = 0; SlotIdx < Mats.Num(); ++SlotIdx)
	{
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 %s slot %d bound"), Entry.MeshPath, SlotIdx),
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
	UMaterialInterface* BarkMaster =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimBark.M_MurimBark"));
	UMaterialInterface* FoliageMaster =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimFoliage.M_MurimFoliage"));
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
	    {TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01.SM_Aquatic_SubmergedRush_01"), 1}};
	for (const FMurimMeshSlotAuditT16& Entry : Meshes)
	{
		VerifySingleMeshSlotAuditT16(Test, Entry, BarkMaster, FoliageMaster);
	}
}

void VerifyMultiSlotBindingHelperT16(FAutomationTestBase& Test)
{
	UMaterialInterface* BarkMi = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Assets/Foliage/MI_Bark_Deciduous.MI_Bark_Deciduous"));
	UMaterialInterface* FoliageMi = LoadObject<UMaterialInterface>(nullptr, MurimAssetPaths::FoliageDeciduousMi);
	UMaterialInterface* RockMi = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Assets/Rocks/MI_Rock_Mountain.MI_Rock_Mountain"));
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
	Test.TestEqual(TEXT("T-ENG-16 2-slot Slot 0 is BLEND_Opaque"),
	               static_cast<uint8>(TwoSlotMesh->GetMaterial(0)->GetBlendMode()),
	               static_cast<uint8>(EBlendMode::BLEND_Opaque));
	Test.TestEqual(TEXT("T-ENG-16 2-slot Slot 1 is BLEND_Masked"),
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
	const FUInt32Property* WpoProp =
	    FindFProperty<FUInt32Property>(VarStruct, TEXT("InstanceWorldPositionOffsetDisableDistance"));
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
			if (const FFloatProperty* DefFloat =
			        FindFProperty<FFloatProperty>(DensityStructProp->Struct, TEXT("Default")))
			{
				Info.Density =
				    DefFloat->GetPropertyValue_InContainer(DensityStructProp->ContainerPtrToValuePtr<void>(ElemPtr));
			}
		}
		if (StartCullProp && StartCullProp->Struct)
		{
			if (const FIntProperty* DefInt = FindFProperty<FIntProperty>(StartCullProp->Struct, TEXT("Default")))
			{
				Info.StartCull =
				    DefInt->GetPropertyValue_InContainer(StartCullProp->ContainerPtrToValuePtr<void>(ElemPtr));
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

bool ReadFbxTypedArrayT16(const uint8* Data, int64 DataLen, int64& Pos, char PType, TArray<double>& OutDoubles,
                          TArray<int32>& OutInts)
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
		if (!FCompression::UncompressMemory(NAME_Zlib, Uncompressed.GetData(), static_cast<int32>(ExpectedBytes),
		                                    RawPtr, static_cast<int32>(CompLen)))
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
			case 'Y':
				Pos += 2;
				break;
			case 'C':
				Pos += 1;
				break;
			case 'I':
			{
				int32 Val = 0;
				if (Pos + 4 <= PropsEnd)
				{
					FMemory::Memcpy(&Val, Data + Pos, 4);
				}
				Node.IntProps.Add(Val);
				Pos += 4;
				break;
			}
			case 'F':
				Pos += 4;
				break;
			case 'D':
			case 'L':
				Pos += 8;
				break;
			case 'S':
			case 'R':
			{
				uint32 SLen = 0;
				if (Pos + 4 > PropsEnd)
				{
					return false;
				}
				FMemory::Memcpy(&SLen, Data + Pos, 4);
				Pos += 4;
				if (Pos + static_cast<int64>(SLen) > PropsEnd)
				{
					return false;
				}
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
	const FMurimFbxNodeT16* ObjectsNode =
	    RootNodes.FindByPredicate([](const FMurimFbxNodeT16& N) { return N.Name == TEXT("Objects"); });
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
		const bool bIsPrimitive =
		    (Kind == TEXT("UCX") || Kind == TEXT("UCP") || Kind == TEXT("UBX") || Kind == TEXT("USP"));
		if (!bIsPrimitive && !bBotanical)
		{
			continue;
		}
		const FMurimFbxNodeT16* VertNode =
		    Geom.Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("Vertices"); });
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
			    [](const FMurimFbxNodeT16& C)
			    { return C.Name == TEXT("LayerElementUV") && C.IntProps.Num() > 0 && C.IntProps[0] == 1; });
			const FMurimFbxNodeT16* PolyNode = Geom.Children.FindByPredicate(
			    [](const FMurimFbxNodeT16& C) { return C.Name == TEXT("PolygonVertexIndex"); });
			if (!Uv1Node || !PolyNode)
			{
				continue;
			}
			const FMurimFbxNodeT16* UvDataNode =
			    Uv1Node->Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("UV"); });
			const FMurimFbxNodeT16* UvIdxNode =
			    Uv1Node->Children.FindByPredicate([](const FMurimFbxNodeT16& C) { return C.Name == TEXT("UVIndex"); });
			const FMurimFbxNodeT16* MapNode = Uv1Node->Children.FindByPredicate(
			    [](const FMurimFbxNodeT16& C) { return C.Name == TEXT("MappingInformationType"); });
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
		const FVector Ext(Elem->Radius + FMath::Abs(UpAxis.X) * (Elem->Length * 0.5),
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
	const FVector Ext(FMath::Abs(Ax.X) * Hx + FMath::Abs(Ay.X) * Hy + FMath::Abs(Az.X) * Hz,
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
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_01.SM_Tree_Deciduous_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_02.SM_Tree_Deciduous_02"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_02.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03.SM_Tree_Deciduous_03"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Deciduous_03.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_01.SM_Tree_Pine_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Pine_02.SM_Tree_Pine_02"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Pine_02.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_01.SM_Bamboo_Grove_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Bamboo_Grove_01.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Bamboo_Grove_02.SM_Bamboo_Grove_02"),
		 TEXT("Staging/Meshes/Foliage/SM_Bamboo_Grove_02.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_01.SM_Tree_Willow_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Willow_01.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Tree_Willow_02.SM_Tree_Willow_02"),
		 TEXT("Staging/Meshes/Foliage/SM_Tree_Willow_02.fbx"), true, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Grass_01.SM_Groundcover_Grass_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_ClearingTurf_01.SM_Groundcover_ClearingTurf_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Groundcover_ClearingTurf_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Wildflower_01.SM_Groundcover_Wildflower_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Groundcover_Wildflower_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Reed_01.SM_Groundcover_Reed_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Groundcover_Reed_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Foliage/SM_Groundcover_Shrub_01.SM_Groundcover_Shrub_01"),
		 TEXT("Staging/Meshes/Foliage/SM_Groundcover_Shrub_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Debris/SM_Debris_Fern_01.SM_Debris_Fern_01"),
		 TEXT("Staging/Meshes/Debris/SM_Debris_Fern_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_WaterLily_01.SM_Aquatic_WaterLily_01"),
		 TEXT("Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Aquatic/SM_Aquatic_SubmergedRush_01.SM_Aquatic_SubmergedRush_01"),
		 TEXT("Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx"), false, false, true},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_01.SM_Rock_Cliff_01"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Cliff_02.SM_Rock_Cliff_02"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_01.SM_Rock_Boulder_01"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Boulder_02.SM_Rock_Boulder_02"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_01.SM_Rock_Scree_01"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Scree_01.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Rocks/SM_Rock_Scree_02.SM_Rock_Scree_02"),
		 TEXT("Staging/Meshes/Rocks/SM_Rock_Scree_02.fbx"), true, true, false},
	    {TEXT("/Game/Environment/Assets/Debris/SM_Debris_FallenLog_01.SM_Debris_FallenLog_01"),
		 TEXT("Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx"), true, true, false}};

	for (const FCollisionAndUvSpec& Spec : Specs)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Spec.AssetPath);
		if (!Mesh)
		{
			continue;
		}
		FinishIntegrationStaticMeshCompilation(Mesh);
		const UBodySetup* Body = Mesh->GetBodySetup();
		if (Spec.bRequireCollision)
		{
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 %s BodySetup valid"), Spec.AssetPath), Body);
			if (Body)
			{
				const int32 TotalElems = Body->AggGeom.GetElementCount();
				Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s custom collision hulls > 0 (got %d)"), Spec.AssetPath,
				                              TotalElems),
				              TotalElems > 0);
				if (Spec.bRequireMurimTerrainProfile)
				{
					Test.TestEqual(
					    FString::Printf(TEXT("T-ENG-16 %s CollisionProfile == MurimTerrain"), Spec.AssetPath),
					    Body->DefaultInstance.GetCollisionProfileName(), FName(TEXT("MurimTerrain")));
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
				Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s LOD0 UV1 non-degenerate"), Spec.AssetPath),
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
				Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s custom collision count == staged (%d)"),
				                               Spec.AssetPath, Staged.Hulls.Num()),
				               ActualHulls.Num(), Staged.Hulls.Num());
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
						const bool bOkX =
						    ExpSz.X > 0.0 &&
						    FMath::Abs(ActualHulls[I].Bounds.Min.X - Exp.Bounds.Min.X) <= 0.02 * ExpSz.X &&
						    FMath::Abs(ActualHulls[I].Bounds.Max.X - Exp.Bounds.Max.X) <= 0.02 * ExpSz.X &&
						    FMath::Abs(ActSz.X - ExpSz.X) <= 0.02 * ExpSz.X;
						const bool bOkY =
						    ExpSz.Y > 0.0 &&
						    FMath::Abs(ActualHulls[I].Bounds.Min.Y - Exp.Bounds.Min.Y) <= 0.02 * ExpSz.Y &&
						    FMath::Abs(ActualHulls[I].Bounds.Max.Y - Exp.Bounds.Max.Y) <= 0.02 * ExpSz.Y &&
						    FMath::Abs(ActSz.Y - ExpSz.Y) <= 0.02 * ExpSz.Y;
						const bool bOkZ =
						    ExpSz.Z > 0.0 &&
						    FMath::Abs(ActualHulls[I].Bounds.Min.Z - Exp.Bounds.Min.Z) <= 0.02 * ExpSz.Z &&
						    FMath::Abs(ActualHulls[I].Bounds.Max.Z - Exp.Bounds.Max.Z) <= 0.02 * ExpSz.Z &&
						    FMath::Abs(ActSz.Z - ExpSz.Z) <= 0.02 * ExpSz.Z;
						if (bOkX && bOkY && bOkZ)
						{
							MatchedIdx = I;
							break;
						}
					}
					Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s %s hull bounds within 2%% of staged FBX"),
					                              Spec.AssetPath, *Exp.Kind),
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
				Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s staged FBX has UV1 corners (%d)"), Spec.RelFbx,
				                              Staged.Uv1Corners.Num()),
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
						const FIntVector Key(FMath::RoundToInt(Corner.Pos.X), FMath::RoundToInt(Corner.Pos.Y),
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
						const FIntVector BaseKey(FMath::RoundToInt(Pos.X), FMath::RoundToInt(Pos.Y),
						                         FMath::RoundToInt(Pos.Z));
						bool bFound = false;
						for (int32 Dx = -1; Dx <= 1 && !bFound; ++Dx)
						{
							for (int32 Dy = -1; Dy <= 1 && !bFound; ++Dy)
							{
								for (int32 Dz = -1; Dz <= 1 && !bFound; ++Dz)
								{
									if (const TArray<FMurimFbxUvCornerT16>* Bucket =
									        StagedLookup.Find(BaseKey + FIntVector(Dx, Dy, Dz)))
									{
										for (const FMurimFbxUvCornerT16& Cand : *Bucket)
										{
											if (FVector3f::Dist(Pos, Cand.Pos) <= 0.05f &&
											    FVector2f::Distance(Uv1, Cand.Uv) <= 5e-3f)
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
					    MatchedVerts, static_cast<int32>(NumVerts));
					Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s UV1 envelope matches staged FBX"), Spec.AssetPath),
					              FVector2f::Distance(ImpMin, StagedMin) <= 5e-3f &&
					                  FVector2f::Distance(ImpMax, StagedMax) <= 5e-3f);
				}
			}
		}
#endif
	}

	// Audit representative SJ021 Shuangjin static meshes across all families for material slots & UBX/UCX hulls
	struct FShuangjinMeshHullAuditSpec
	{
		const TCHAR* AssetPath;
		bool bRequireHulls;
	};
	static const FShuangjinMeshHullAuditSpec ShuangjinMeshes[] = {
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_YunchuanDeltaHorizon.SM_YunchuanDeltaHorizon"), false},
	    {TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinEstuaryWater.SM_ShuangjinEstuaryWater"), false},
	    {TEXT("/Game/Environment/Shuangjin/Water/SM_ShuangjinCanalNetwork.SM_ShuangjinCanalNetwork"), false},
	    {TEXT("/Game/Environment/Shuangjin/Water/SM_LanternWard_Skyline.SM_LanternWard_Skyline"), false},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D1_Connections.SM_Street_D1_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D2_Connections.SM_Street_D2_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D3_Connections.SM_Street_D3_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D4_Connections.SM_Street_D4_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D5_Connections.SM_Street_D5_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Ground/SM_Street_D6_Connections.SM_Street_D6_Connections"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D1_01.SM_Kit_D1_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D2_01.SM_Kit_D2_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D3_01.SM_Kit_D3_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D4_01.SM_Kit_D4_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D5_01.SM_Kit_D5_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Architecture/SM_Kit_D6_01.SM_Kit_D6_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_StoneArch_01.SM_Port_StoneArch_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_TimberBridge_01.SM_Port_TimberBridge_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_FreightPier_01.SM_Port_FreightPier_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_Landing_01.SM_Port_Landing_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_Embankment_01.SM_Port_Embankment_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_WaterStair_01.SM_Port_WaterStair_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Waterfront/SM_Port_BoatShed_01.SM_Port_BoatShed_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_SingleHinged_01.SM_Door_SingleHinged_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_DoubleHinged_01.SM_Door_DoubleHinged_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_SlidingLattice_01.SM_Door_SlidingLattice_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Door_CourtyardGate_01.SM_Door_CourtyardGate_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_BlackMarketDen_Ext.SM_Landmark_BlackMarketDen_Ext"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_BlackMarketDen_Int.SM_Landmark_BlackMarketDen_Int"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CanalWarehouse_Ext.SM_Landmark_CanalWarehouse_Ext"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CanalWarehouse_Int.SM_Landmark_CanalWarehouse_Int"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_PortGuildhall_Ext.SM_Landmark_PortGuildhall_Ext"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_PortGuildhall_Int.SM_Landmark_PortGuildhall_Int"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Ext.SM_Landmark_CustomsHouse_Ext"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_CustomsHouse_Int.SM_Landmark_CustomsHouse_Int"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Ext.SM_Landmark_GrandTeahouse_Ext"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_GrandTeahouse_Int.SM_Landmark_GrandTeahouse_Int"),
		 true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_MartialHall_Ext.SM_Landmark_MartialHall_Ext"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_MartialHall_Int.SM_Landmark_MartialHall_Int"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_HarborShrine_Ext.SM_Landmark_HarborShrine_Ext"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_HarborShrine_Int.SM_Landmark_HarborShrine_Int"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_SignalTower_Ext.SM_Landmark_SignalTower_Ext"), true},
	    {TEXT("/Game/Environment/Shuangjin/Landmarks/SM_Landmark_SignalTower_Int.SM_Landmark_SignalTower_Int"), true},
	    {TEXT("/Game/Environment/Shuangjin/Interiors/SM_Int_Furniture_01.SM_Int_Furniture_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Interiors/SM_Int_Decor_01.SM_Int_Decor_01"), false},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Trade_Stall_01.SM_Trade_Stall_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Trade_Goods_01.SM_Trade_Goods_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Trade_Freight_01.SM_Trade_Freight_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Junk_01.SM_Vessel_Junk_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Merchant_01.SM_Vessel_Merchant_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Fishing_01.SM_Vessel_Fishing_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Sampan_01.SM_Vessel_Sampan_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Props/SM_Vessel_Utility_01.SM_Vessel_Utility_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_StreetLantern_01.SM_Light_StreetLantern_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_InteriorLamp_01.SM_Light_InteriorLamp_01"), false},
	    {TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_HearthEmbers_01.SM_Light_HearthEmbers_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_SignalBeacon_01.SM_Light_SignalBeacon_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Details/SM_Trace_Ceramic_01.SM_Trace_Ceramic_01"), false},
	    // Shuangjin v0.2.2/v0.2.12/v0.2.13/v0.2.14/v0.2.16 (SJ0216) OpenStorefronts, LanternGarland & ART-033 Connectives
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Storefront_ArcadeBay_01.SM_Storefront_ArcadeBay_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Doors/SM_Storefront_FoldedShutter_01.SM_Storefront_FoldedShutter_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_LanternGarland_01.SM_Light_LanternGarland_01"), false},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_Paifang_01.SM_Conn_Paifang_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_Paifang_07.SM_Conn_Paifang_07"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CourtyardWall_01.SM_Conn_CourtyardWall_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_01.SM_Conn_MarketArcade_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_09.SM_Conn_MarketArcade_09"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_10.SM_Conn_MarketArcade_10"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MarketArcade_11.SM_Conn_MarketArcade_11"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_OverheadSpan_01.SM_Conn_OverheadSpan_01"), false},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_OverheadSpan_13.SM_Conn_OverheadSpan_13"), false},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_01.SM_Conn_MasonryRetain_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_11.SM_Conn_MasonryRetain_11"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_MasonryRetain_12.SM_Conn_MasonryRetain_12"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CivicFocal_01.SM_Conn_CivicFocal_01"), true},
	    {TEXT("/Game/Environment/Shuangjin/Connectives/SM_Conn_CivicFocal_13.SM_Conn_CivicFocal_13"), true}};
	for (const FShuangjinMeshHullAuditSpec& Entry : ShuangjinMeshes)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Entry.AssetPath);
		Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded Shuangjin mesh %s"), Entry.AssetPath), Mesh);
		if (!Mesh)
		{
			continue;
		}
		FinishIntegrationStaticMeshCompilation(Mesh);
		const FString AssetPathStr(Entry.AssetPath);
		const bool bAuditNaniteOn = AssetPathStr.Contains(TEXT("SM_Conn_MarketArcade_09")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_MarketArcade_10")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_MarketArcade_11")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_MasonryRetain_11")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_MasonryRetain_12")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_Paifang_07")) ||
		                            AssetPathStr.Contains(TEXT("SM_Conn_CivicFocal_13"));
		if (bAuditNaniteOn)
		{
#if WITH_EDITORONLY_DATA
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s Nanite ON"), Entry.AssetPath),
			              static_cast<bool>(Mesh->GetNaniteSettings().bEnabled));
#else
			Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s HasValidNaniteData"), Entry.AssetPath),
			              Mesh->HasValidNaniteData());
#endif
		}
		else if (AssetPathStr.Contains(TEXT("SM_Conn_OverheadSpan_13")))
		{
#if WITH_EDITORONLY_DATA
			Test.TestFalse(FString::Printf(TEXT("T-ENG-16 %s Nanite OFF (wind cloth WPO)"), Entry.AssetPath),
			               static_cast<bool>(Mesh->GetNaniteSettings().bEnabled));
#else
			Test.TestFalse(FString::Printf(TEXT("T-ENG-16 %s HasValidNaniteData OFF"), Entry.AssetPath),
			               Mesh->HasValidNaniteData());
#endif
		}
		const TArray<FStaticMaterial>& Mats = Mesh->GetStaticMaterials();
		Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s material slots >= 1"), Entry.AssetPath), Mats.Num() >= 1);
		for (int32 SlotIdx = 0; SlotIdx < Mats.Num(); ++SlotIdx)
		{
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 %s slot %d bound"), Entry.AssetPath, SlotIdx),
			                 Mats[SlotIdx].MaterialInterface.Get());
		}
		const UBodySetup* Body = Mesh->GetBodySetup();
		if (Entry.bRequireHulls)
		{
			Test.TestNotNull(FString::Printf(TEXT("T-ENG-16 %s BodySetup valid"), Entry.AssetPath), Body);
			if (Body)
			{
				Test.TestTrue(FString::Printf(TEXT("T-ENG-16 %s custom collision hulls > 0 (got %d)"), Entry.AssetPath,
				                              Body->AggGeom.GetElementCount()),
				              Body->AggGeom.GetElementCount() > 0);
			}
		}
	}
}

#if WITH_EDITOR
void VerifyLandscapeSamplersShared(FAutomationTestBase& Test, const TCHAR* TestTag)
{
	UMaterial* LandMat =
	    LoadObject<UMaterial>(nullptr, TEXT("/Game/Core/M_MurimShuangjinLandscape.M_MurimShuangjinLandscape"));
	Test.TestNotNull(FString::Printf(TEXT("%s Loaded M_MurimShuangjinLandscape"), TestTag), LandMat);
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
	Test.TestTrue(
	    FString::Printf(TEXT("%s M_MurimShuangjinLandscape texture samples >= 18 (got %d)"), TestTag, SampleNodes),
	    SampleNodes >= 18);
	Test.TestTrue(FString::Printf(TEXT("%s M_MurimShuangjinLandscape uses shared Wrap & Clamp samplers"), TestTag),
	              bWrapShared && bClampShared);
	Test.TestTrue(FString::Printf(TEXT("%s M_MurimShuangjinLandscape authored samplers <= 14 (got %d)"), TestTag,
	                              EstimatedSamplers),
	              EstimatedSamplers > 0 && EstimatedSamplers <= 14);

	if (FMaterialResource* Res = LandMat->GetMaterialResource(GMaxRHIShaderPlatform))
	{
		if (FApp::CanEverRender() && !Res->IsGameThreadShaderMapComplete())
		{
			LandMat->CacheShaders(EMaterialShaderPrecompileMode::Synchronous);
		}
		const int32 CompiledSamplers = Res->GetSamplerUsage();
		if (CompiledSamplers >= 0)
		{
			Test.TestTrue(FString::Printf(TEXT("%s M_MurimShuangjinLandscape compiled samplers <= 14 (got %d)"),
			                              TestTag, CompiledSamplers),
			              CompiledSamplers <= 14);
		}
		else if (!FApp::CanEverRender())
		{
			Test.AddInfo(FString::Printf(
			    TEXT("%s M_MurimShuangjinLandscape compiled-sampler check skipped headless (-nullrhi); authored "
			         "sampler limit (%d <= 14) still enforced."),
			    TestTag, EstimatedSamplers));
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
	    TEXT("/Game/Environment/Assets/Foliage/LGT_WoodlandUnderstory.LGT_WoodlandUnderstory")};
	for (const TCHAR* LgtPath : LgtPaths)
	{
		TArray<FMurimLgtVarietyInfo> Varieties;
		Test.TestTrue(FString::Printf(TEXT("T-ENG-16 Loaded %s"), LgtPath),
		              ReadLgtVarieties(LgtPath, Varieties) && Varieties.Num() > 0);
		for (int32 Idx = 0; Idx < Varieties.Num(); ++Idx)
		{
			Test.TestEqual(FString::Printf(TEXT("T-ENG-16 %s variety %d WPO disable == 8500 cm"), LgtPath, Idx),
			               Varieties[Idx].WpoDisableDist, 8500u);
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
			Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects MeadowGrass"),
			              NamedRoots.Contains(FName(TEXT("MeadowGrass"))));
			Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects ClearingTurf"),
			              NamedRoots.Contains(FName(TEXT("ClearingTurf"))));
			Test.TestTrue(TEXT("T-ENG-16 M_MurimLandscape GrassOutput connects WoodlandUnderstory"),
			              NamedRoots.Contains(FName(TEXT("WoodlandUnderstory"))));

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
				    FString::Printf(TEXT("T-ENG-16 M_MurimLandscape %s hard-zeroed by ClearingTurf >= 0.75 gate"),
					                NonTurfPin),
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
			    WinterHandoff->Code.Contains(TEXT("smoothstep")) && WinterHandoff->Code.Contains(TEXT("6200.0")) &&
			        WinterHandoff->Code.Contains(TEXT("8200.0")) && !WinterHandoff->Code.Contains(TEXT("15500")) &&
			        !WinterHandoff->Code.Contains(TEXT("24000")));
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
		Test.TestTrue(TEXT("T-ENG-16 M_MurimWater encodes T_Water_FlowMap B >= 0.30 calm-pool deadzone"),
		              bFlowMap && bDeadzone030 && bRampScale);
	}

	// 5. MF_MurimWeatherSurface: frac() + (Nx, Ny) inverse-quadrant rotated puddle ripples
	UMaterialFunction* WeatherFn =
	    LoadObject<UMaterialFunction>(nullptr, TEXT("/Game/Core/MF_MurimWeatherSurface.MF_MurimWeatherSurface"));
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
				if (FMath::IsNearlyEqual(C->R, 68.0f, 1e-3f))
				{
					bTile68 = true;
				}
				if (FMath::IsNearlyEqual(C->R, 113.0f, 1e-3f))
				{
					bTile113 = true;
				}
			}
		}
		Test.TestNotNull(TEXT("T-ENG-16 MF_MurimWeatherSurface has Puddle cell custom node"), PuddleCell);
		Test.TestNotNull(TEXT("T-ENG-16 MF_MurimWeatherSurface has Inverse quadrant custom node"), InverseQuadrant);
		if (PuddleCell)
		{
			Test.TestTrue(TEXT("T-ENG-16 MF_MurimWeatherSurface Puddle cell wraps UV via frac(grid) & frac(WindTime)"),
			              PuddleCell->Code.Contains(TEXT("frac(grid)")) &&
			                  PuddleCell->Code.Contains(TEXT("frac(WindTime")) && bTile68 && bTile113);
		}
		if (InverseQuadrant)
		{
			Test.TestTrue(TEXT("T-ENG-16 MF_MurimWeatherSurface counter-rotates tangent (Nx, Ny) by quadrant"),
			              InverseQuadrant->Code.Contains(TEXT("CellData.zw")) &&
			                  InverseQuadrant->Code.Contains(TEXT("N.xy")));
		}

		// Verify Shuangjin dry-mask exposure wiring inside MF_MurimWeatherSurface
		bool bHasShelterBoundsMpc = false;
		bool bHasDryMaskTex = false;
		bool bHasInteriorScalar = false;
		const UMaterialExpressionCustom* ExposureNode = nullptr;
		for (const TObjectPtr<UMaterialExpression>& Expr : WeatherFn->GetExpressions())
		{
			if (const UMaterialExpressionCollectionParameter* Cp =
			        Cast<UMaterialExpressionCollectionParameter>(Expr.Get()))
			{
				if (Cp->ParameterName == MurimMpcParams::ShelterBoundsMinMax)
				{
					bHasShelterBoundsMpc = true;
				}
			}
			if (const UMaterialExpressionTextureSample* Ts = Cast<UMaterialExpressionTextureSample>(Expr.Get()))
			{
				if (Ts->Texture && Ts->Texture->GetName() == TEXT("T_Shuangjin_Mask_InteriorDry"))
				{
					bHasDryMaskTex = true;
				}
			}
			if (const UMaterialExpressionScalarParameter* Sp = Cast<UMaterialExpressionScalarParameter>(Expr.Get()))
			{
				if (Sp->ParameterName == FName(TEXT("bIsInteriorDry")))
				{
					bHasInteriorScalar = true;
				}
			}
			if (const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(Expr.Get()))
			{
				if (Custom->Description == TEXT("Shuangjin exposure"))
				{
					ExposureNode = Custom;
				}
			}
		}
		Test.TestTrue(TEXT("T-ENG-16 MF_MurimWeatherSurface references MPC ShelterBoundsMinMax"), bHasShelterBoundsMpc);
		Test.TestTrue(TEXT("T-ENG-16 MF_MurimWeatherSurface samples T_Shuangjin_Mask_InteriorDry"), bHasDryMaskTex);
		Test.TestTrue(TEXT("T-ENG-16 MF_MurimWeatherSurface exposes bIsInteriorDry parameter"), bHasInteriorScalar);
		Test.TestNotNull(TEXT("T-ENG-16 MF_MurimWeatherSurface has Shuangjin exposure node"), ExposureNode);
	}
#endif
}
} // namespace

// T-ENG-12: Full L_Shuangjin + AMurimGameMode + UIThemeConfig.json integration lifecycle.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFullIntegrationLifecycleT12Test,
                                 "MurimGame.Integration.T_ENG_12_ShuangjinFullLifecycle", GMurimIntegrationTestFlags)

bool FMurimFullIntegrationLifecycleT12Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	// Verify native ALandscape + 4 streaming proxies in L_Shuangjin with zero legacy HomeValley fallback
	int32 NativeLandscapeCount = 0;
	int32 LandscapeProxyCount = 0;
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
		else if (ClassName == FName(TEXT("LandscapeStreamingProxy")))
		{
			++LandscapeProxyCount;
		}
		if (const AStaticMeshActor* MeshActor = Cast<AStaticMeshActor>(Actor))
		{
			const UStaticMeshComponent* MeshComp = MeshActor->GetStaticMeshComponent();
			const UStaticMesh* Mesh = MeshComp ? MeshComp->GetStaticMesh() : nullptr;
			const FString MeshName = Mesh ? Mesh->GetName() : FString();
			const FString ActorName = MeshActor->GetName();
			if (ActorName.Contains(TEXT("SM_HomeValleyTerrain")) || MeshName.Contains(TEXT("SM_HomeValleyTerrain")) ||
			    ActorName.Contains(TEXT("SM_HomeValleyStream")) || MeshName.Contains(TEXT("SM_HomeValleyStream")))
			{
				bHasLegacyTerrainFallback = true;
			}
		}
	}
	TestTrue(TEXT("T-ENG-12 Native ALandscape present in L_Shuangjin"), NativeLandscapeCount >= 1);
	TestEqual(TEXT("T-ENG-12 Four LandscapeStreamingProxy actors present in L_Shuangjin"), LandscapeProxyCount, 4);
	TestFalse(TEXT("T-ENG-12 Zero SM_HomeValleyTerrain/SM_HomeValleyStream fallback"), bHasLegacyTerrainFallback);

	// Verify L_Shuangjin terrain collision, UIThemeConfig.json, and live door registry
	FHitResult TerrainHit;
	const bool bTerrainHit = Refs.World->LineTraceSingleByChannel(
	    TerrainHit, FVector(-17200.0, -1800.0, 20000.0), FVector(-17200.0, -1800.0, -5000.0), ECC_MurimTerrain);
	TestTrue(TEXT("T-ENG-12 L_Shuangjin terrain blocks ECC_MurimTerrain at Twin-Ford"), bTerrainHit);
	UMurimUIStyleHelper* Helper = Refs.UI->GetStyleHelper();
	TestTrue(TEXT("T-ENG-12 UIThemeConfig.json loaded from disk"), Helper && Helper->DidLoadFromDisk());

	TArray<FMurimDoorInstanceSpec> DoorSpecs;
	TestTrue(TEXT("T-ENG-12 Loaded v3 ShuangjinDoors.json"),
	         UMurimConfigFileLoader::LoadShuangjinDoorsConfig(DoorSpecs));
	TestEqual(TEXT("T-ENG-12 v3 ShuangjinDoors count == 441"), DoorSpecs.Num(),
	          MurimConfigLimits::ExpectedWorkingDoors);
	TestEqual(TEXT("T-ENG-12 Live Shuangjin doors match v3 manifest"), Refs.DoorRegistry->GetDoorCount(),
	          DoorSpecs.Num());
	{
		TSharedPtr<FJsonObject> BldRoot;
		FString BldWarn;
		const FString BldPath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::ShuangjinBuildings);
		TestTrue(TEXT("T-ENG-12 Loaded v3 ShuangjinBuildings.json summary"),
		         UMurimConfigFileLoader::LoadBoundedJsonFromDisk(BldPath, MurimDataFiles::ShuangjinBuildings, BldRoot,
		                                                         BldWarn) &&
		             BldRoot.IsValid());
		if (BldRoot.IsValid())
		{
			int32 SchemaVer = 0;
			int32 MotionCats = 0;
			int32 StandingCount = 0;
			BldRoot->TryGetNumberField(TEXT("schemaVersion"), SchemaVer);
			BldRoot->TryGetNumberField(TEXT("motionCategoryCount"), MotionCats);
			BldRoot->TryGetNumberField(TEXT("standingBuildingCount"), StandingCount);
			TestEqual(TEXT("T-ENG-12 ShuangjinBuildings.json schemaVersion == 3"), SchemaVer, 3);
			TestEqual(TEXT("T-ENG-12 ShuangjinBuildings.json standingBuildingCount == 463"), StandingCount,
			          MurimConfigLimits::ExpectedStandingBuildings);
			TestEqual(TEXT("T-ENG-12 ShuangjinBuildings.json motionCategoryCount == 16"), MotionCats,
			          FMurimMotionModel::MotionCategoryCount);
		}
		FMurimMotionConfig MotionCfg;
		TestTrue(TEXT("T-ENG-12 Loaded ShuangjinMotion.json"),
		         UMurimConfigFileLoader::LoadShuangjinMotionConfig(MotionCfg));
		TestEqual(TEXT("T-ENG-12 16 motion categories active"), FMurimMotionModel::MotionCategoryCount, 16);
	}
	TestNotNull(TEXT("T-ENG-12 MPC_SJMotion loads cleanly"),
	            LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcSJMotion));
	TestTrue(TEXT("T-ENG-12 City shelter grid valid and activatable"), Refs.TW->CanActivateCityShelterGrid());
#if !UE_BUILD_SHIPPING
	TestEqual(TEXT("T-ENG-12 Moored berths registered == 84"), Refs.TW->GetRegisteredBerthCount(),
	          MurimConfigLimits::ExpectedBerths);
#endif
	const TArray<AMurimDoorActor*> Doors = Refs.DoorRegistry->GetRegisteredDoors();
	AMurimDoorActor* TestDoor = Doors.Num() > 0 ? Doors[0] : nullptr;
	TestNotNull(TEXT("T-ENG-12 Live registered AMurimDoorActor resolved"), TestDoor);

	// 1. Launch -> Title Screen (overlay + drift + HUD hidden + clock inactive)
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 Launch"));

	// 2. Click Start -> fresh Year 1 Spring Day 1 08:00 Clear Twin-Ford spawn, doors closed
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	VerifyFreshSessionState(*this, Refs, TEXT("T-ENG-12 Start1"));

	// 3. Open door + step speed + Pass Time (+1 Day) + F10 HUD hide
	MutateCitySessionStateT12(*this, Refs, TestDoor);

	// 4. Esc -> Return to Title (immediate Title restore, HUD hidden, clock inactive)
	Refs.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-12 Esc opens PauseMenu before ReturnToTitle"), static_cast<uint8>(Refs.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	Refs.UI->GetPauseMenuWidget()->ClickReturnToTitle();
	VerifyTitleScreenState(*this, Refs, TEXT("T-ENG-12 ReturnToTitle"));

	// 5. Second Start -> fresh Year 1 Spring Day 1 08:00 Clear Twin-Ford reset, all doors Closed
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	VerifyFreshSessionState(*this, Refs, TEXT("T-ENG-12 Start2"));

	// 6. Verify Quit trigger from both Esc menu and Title Screen
	VerifyDualQuitTriggers(*this, Refs);

	return !HasAnyErrors();
}

// T-ENG-15: End-to-end 10-VFX, doors & lantern pause-freeze plus UI/VFX reference parity check.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimEndToEndVfxAndUiPreservationT15Test,
                                 "MurimGame.Integration.T_ENG_15_TenVfxPauseFreezeAndUiPreservation",
                                 GMurimIntegrationTestFlags)

bool FMurimEndToEndVfxAndUiPreservationT15Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TestNotNull(TEXT("T-ENG-15 MPC_MurimWorldState asset loads cleanly"),
	            LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcWorldState));
	TestNotNull(TEXT("T-ENG-15 MPC_SJMotion asset loads cleanly"),
	            LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcSJMotion));
	VerifyPreservedUiAssetsT15(*this, Refs);

	if (UMurimTitleScreenWidget* Title = Refs.UI->GetTitleScreenWidget())
	{
		Title->ClickStart();
	}
#if !UE_BUILD_SHIPPING
	VerifyEightVfxBindingsAndPauseFreezeT15(*this, Refs);
	VerifySJLocalSourcesPauseFreezeT15(*this, Refs);
#endif

	return !HasAnyErrors();
}

// T-ENG-17: L_Shuangjin renderer, RVT, WorldPartition HLOD/OFPA, Nanite, material graph & VFX/UI parity audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinRendererRvtWpAuditT17Test,
                                 "MurimGame.Integration.T_ENG_17_ShuangjinRendererRvtWpAndMaterialTimeAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinRendererRvtWpAuditT17Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	VerifySkyLightAndPostProcessT17(*this, Refs.World);
	VerifyRvtTileCountT17(*this, TEXT("/Game/Core/RVT_Shuangjin_Surface.RVT_Shuangjin_Surface"), 9);
	VerifyRvtTileCountT17(*this, TEXT("/Game/Core/RVT_Shuangjin_Height.RVT_Shuangjin_Height"), 8);
	VerifyNaniteMeshesT17(*this, Refs.World);

	// Verify WorldPartition & HLOD/OFPA health across all placed StaticMeshActors
	TestTrue(TEXT("T-ENG-17 L_Shuangjin IsPartitionedWorld"), Refs.World->IsPartitionedWorld());
	TestTrue(TEXT("T-ENG-17 HLODLayer_Instanced exists"),
	         FPackageName::DoesPackageExist(TEXT("/Game/Maps/L_Shuangjin/HLOD/HLODLayer_Instanced")));
	TestTrue(TEXT("T-ENG-17 HLODLayer_Merged exists"),
	         FPackageName::DoesPackageExist(TEXT("/Game/Maps/L_Shuangjin/HLOD/HLODLayer_Merged")));
	int32 NullStaticMeshComponents = 0;
	int32 TotalStaticMeshComponents = 0;
	int32 TotalStaticMeshInstances = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		TArray<UStaticMeshComponent*> Comps;
		Actor->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			if (!Comp)
			{
				continue;
			}
			++TotalStaticMeshComponents;
			if (Comp->GetStaticMesh() == nullptr)
			{
				if (Actor->IsA<AStaticMeshActor>() || Comp->IsA<UInstancedStaticMeshComponent>())
				{
					++NullStaticMeshComponents;
				}
				continue;
			}
			if (const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp))
			{
				TotalStaticMeshInstances += Ism->GetInstanceCount();
			}
			else
			{
				++TotalStaticMeshInstances;
			}
		}
	}
	TestTrue(TEXT("T-ENG-17 StaticMeshComponents present > 50"), TotalStaticMeshComponents > 50);
	TestTrue(TEXT("T-ENG-17 Placed StaticMesh instances > 500"), TotalStaticMeshInstances > 500);
	TestEqual(TEXT("T-ENG-17 Zero missing StaticMesh references"), NullStaticMeshComponents, 0);

	// v0.2.1: 64 landscape components, 4 proxies, executed PCG, phase-driven MPC_SJMotion & 5 scalability presets
	int32 LandscapeComponentCount = 0;
	int32 LandscapeProxyCountT17 = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		if (Actor->GetClass()->GetFName() == FName(TEXT("LandscapeStreamingProxy")))
		{
			++LandscapeProxyCountT17;
		}
		TArray<UActorComponent*> Comps;
		Actor->GetComponents(Comps);
		for (const UActorComponent* Comp : Comps)
		{
			if (Comp && Comp->GetClass()->GetFName() == FName(TEXT("LandscapeComponent")))
			{
				++LandscapeComponentCount;
			}
		}
	}
	TestEqual(TEXT("T-ENG-17 64 LandscapeComponents present in L_Shuangjin"), LandscapeComponentCount, 64);
	TestEqual(TEXT("T-ENG-17 4 LandscapeStreamingProxy actors present"), LandscapeProxyCountT17, 4);
	TestTrue(TEXT("T-ENG-17 PCG_Shuangjin_Foliage package exists"),
	         FPackageName::DoesPackageExist(TEXT("/Game/Environment/PCG/PCG_Shuangjin_Foliage")));
	TestNotNull(TEXT("T-ENG-17 MPC_SJMotion loads cleanly"),
	            LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcSJMotion));
	for (int32 PresetIdx = 0; PresetIdx <= 4; ++PresetIdx)
	{
		Scalability::FQualityLevels Levels;
		Levels.SetFromSingleQualityLevel(PresetIdx);
		TestEqual(FString::Printf(TEXT("T-ENG-17 Scalability preset %d maps cleanly"), PresetIdx),
		          Levels.GetSingleQualityLevel(), PresetIdx);
	}

#if WITH_EDITOR
	VerifyNoUnpausableMaterialTimeT17(*this);
#endif
	// Preserved UI assets and 8-VFX pause-freeze are audited in T-ENG-15.

	return !HasAnyErrors();
}

// T-ENG-16: Shuangjin 27 ART-003..029 asset, custom collision hull, Nanite, sampler cap & dry-mask audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinAssetCollisionMaterialAuditT16Test,
                                 "MurimGame.Integration.T_ENG_16_ShuangjinAssetCollisionAndMaterialAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinAssetCollisionMaterialAuditT16Test::RunTest(const FString& Parameters)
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
	// Preserved UI assets are audited in T-ENG-15.

	// v0.2.1: MPC_SJMotion parameters, 8 NS_SJ_* emitter handles, 6 detail atlases, ContactMap
	if (const UMaterialParameterCollection* MotionMpc =
	        LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcSJMotion))
	{
		TestEqual(TEXT("T-ENG-16 MPC_SJMotion scalar count == 2"), MotionMpc->ScalarParameters.Num(), 2);
		TestEqual(TEXT("T-ENG-16 MPC_SJMotion vector count == 6"), MotionMpc->VectorParameters.Num(), 6);
	}
	else
	{
		AddError(TEXT("T-ENG-16 Failed to load MPC_SJMotion"));
	}
	static const TCHAR* const SJLocalVfx[8] = {MurimAssetPaths::SJFloatersVfx, MurimAssetPaths::SJChimneyVfx,
	                                           MurimAssetPaths::SJCookingVfx,  MurimAssetPaths::SJIncenseVfx,
	                                           MurimAssetPaths::SJDustVfx,     MurimAssetPaths::SJDripVfx,
	                                           MurimAssetPaths::SJDrainVfx,    MurimAssetPaths::SJSplashVfx};
	for (const TCHAR* VfxPath : SJLocalVfx)
	{
		const UNiagaraSystem* Sys = LoadObject<UNiagaraSystem>(nullptr, VfxPath);
		TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded %s"), VfxPath), Sys);
		if (Sys)
		{
			TestTrue(FString::Printf(TEXT("T-ENG-16 %s has >= 1 emitter handle"), VfxPath),
			         Sys->GetEmitterHandles().Num() >= 1);
		}
	}
	TestNotNull(TEXT("T-ENG-16 Loaded T_Shuangjin_ContactMap"),
	            LoadObject<UTexture2D>(
	                nullptr, TEXT("/Game/Environment/Shuangjin/Water/T_Shuangjin_ContactMap.T_Shuangjin_ContactMap")));
	static const TCHAR* const DetailFamilies[6] = {TEXT("Joinery"), TEXT("Trade"),     TEXT("Household"),
	                                               TEXT("Textile"), TEXT("Lettering"), TEXT("Contact")};
	for (const TCHAR* Fam : DetailFamilies)
	{
		for (const TCHAR* Suffix : {TEXT("D"), TEXT("N"), TEXT("ORM")})
		{
			const FString AssetPath = FString::Printf(TEXT("/Game/Environment/Shuangjin/Detail/T_SJ_%s_%s.T_SJ_%s_%s"),
			                                          Fam, Suffix, Fam, Suffix);
			TestNotNull(FString::Printf(TEXT("T-ENG-16 Loaded detail texture %s"), *AssetPath),
			            LoadObject<UTexture2D>(nullptr, *AssetPath));
		}
	}

	// v0.2.2: M_SJ_Water stochastic hex macro swell, M_MurimRoofTile W07 exposed clay & canvas, HISM shared MI cap,
	// Storefront collision
	UMaterialInterface* WaterMatIfc =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Shuangjin/Motion/M_SJ_Water.M_SJ_Water"));
	TestNotNull(TEXT("T-ENG-16 Loaded M_SJ_Water"), WaterMatIfc);
	UMaterialInterface* RoofMatIfc =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimRoofTile.M_MurimRoofTile"));
	TestNotNull(TEXT("T-ENG-16 Loaded M_MurimRoofTile"), RoofMatIfc);
#if WITH_EDITOR
	if (const UMaterial* WaterMat = Cast<UMaterial>(WaterMatIfc))
	{
		bool bFoundHexSwell = false;
		for (const UMaterialExpression* Expr : WaterMat->GetExpressions())
		{
			if (const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(Expr))
			{
				if (Custom->Description == TEXT("Stochastic hex macro swell"))
				{
					bFoundHexSwell = true;
					TestTrue(TEXT("T-ENG-16 Stochastic hex macro swell rotates 37.4 deg (.7944146) with 1.7321 octave"),
					         (Custom->Code.Contains(TEXT(".7944146")) || Custom->Code.Contains(TEXT("37.4"))) &&
					             Custom->Code.Contains(TEXT("1.7321")));
					break;
				}
			}
		}
		TestTrue(TEXT("T-ENG-16 M_SJ_Water contains Stochastic hex macro swell expression"), bFoundHexSwell);
	}
	if (const UMaterial* RoofMat = Cast<UMaterial>(RoofMatIfc))
	{
		bool bFoundW07 = false;
		for (const UMaterialExpression* Expr : RoofMat->GetExpressions())
		{
			if (const UMaterialExpressionCustom* Custom = Cast<UMaterialExpressionCustom>(Expr))
			{
				if (Custom->Description == TEXT("W07 exposed clay and canvas"))
				{
					bFoundW07 = true;
					break;
				}
			}
		}
		TestTrue(TEXT("T-ENG-16 M_MurimRoofTile contains W07 exposed clay and canvas expression"), bFoundW07);
	}
#endif

	TSet<FString> SharedHismMaterials;
	int32 StorefrontCompCount = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		TArray<UStaticMeshComponent*> Comps;
		It->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			if (!Comp || !Comp->GetStaticMesh())
			{
				continue;
			}
			const FString MeshName = Comp->GetStaticMesh()->GetName();
			if (const UHierarchicalInstancedStaticMeshComponent* Hism =
			        Cast<UHierarchicalInstancedStaticMeshComponent>(Comp))
			{
				const bool bCountableVariant =
				    MeshName.StartsWith(TEXT("SM_Trade_")) || MeshName.StartsWith(TEXT("SM_Int_")) ||
				    MeshName.StartsWith(TEXT("SM_Light_")) || MeshName.StartsWith(TEXT("SM_Trace_"));
				if (bCountableVariant && Hism->GetInstanceCount() > 0)
				{
					for (int32 SlotIdx = 0; SlotIdx < Hism->GetNumMaterials(); ++SlotIdx)
					{
						if (const UMaterialInterface* MatIfc = Hism->GetMaterial(SlotIdx))
						{
							if (MatIfc->GetName().StartsWith(TEXT("MI_")))
							{
								SharedHismMaterials.Add(MatIfc->GetPathName());
							}
						}
					}
				}
			}
			if (MeshName.StartsWith(TEXT("SM_Storefront_")))
			{
				++StorefrontCompCount;
				TestEqual(FString::Printf(TEXT("T-ENG-16 Storefront %s uses ECC_WorldStatic"), *MeshName),
				          static_cast<uint8>(Comp->GetCollisionObjectType()), static_cast<uint8>(ECC_WorldStatic));
				TestEqual(FString::Printf(TEXT("T-ENG-16 Storefront %s ignores ECC_MurimInteractable"), *MeshName),
				          static_cast<uint8>(Comp->GetCollisionResponseToChannel(ECC_MurimInteractable)),
				          static_cast<uint8>(ECR_Ignore));
			}
		}
	}
	TestTrue(FString::Printf(TEXT("T-ENG-16 Shared MI_* count across HISM components <= 24 (got %d)"),
	                         SharedHismMaterials.Num()),
	         SharedHismMaterials.Num() > 0 && SharedHismMaterials.Num() <= 24);
	TestTrue(TEXT("T-ENG-16 OpenStorefront frames placed in L_Shuangjin (>= 1)"), StorefrontCompCount >= 1);

	return !HasAnyErrors();
}

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
namespace
{
const UNiagaraDataInterfaceArrayFloat4* ReadShelterBoxesDiT25(const UNiagaraComponent* Comp)
{
	if (!Comp)
	{
		return nullptr;
	}
	const FNiagaraVariable ShelterVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat4::StaticClass()),
	                                  MurimNiagaraParams::ShelterRoofBoxes);
	return Cast<UNiagaraDataInterfaceArrayFloat4>(Comp->GetOverrideParameters().GetDataInterface(ShelterVar));
}

struct FMurimDryMaskSamplerT25
{
	int32 Width = 0;
	int32 Height = 0;
	ETextureSourceFormat Format = TSF_Invalid;
	TArray64<uint8> Bytes;
	FVector4f BoundsMinMax = FVector4f(-26400.0f, -28800.0f, 24800.0f, 28800.0f);
	UTexture2D* LoadedTexture = nullptr;

	bool Load(const FVector4f& InBoundsMinMax)
	{
		BoundsMinMax = InBoundsMinMax;
#if WITH_EDITORONLY_DATA
		UTexture2D* Tex = LoadObject<UTexture2D>(
		    nullptr, TEXT("/Game/Materials/Shuangjin/T_Shuangjin_Mask_InteriorDry.T_Shuangjin_Mask_InteriorDry"));
		if (!Tex || Tex->Source.GetSizeX() != 2048 || Tex->Source.GetSizeY() != 2048)
		{
			return false;
		}
		LoadedTexture = Tex;
		Width = Tex->Source.GetSizeX();
		Height = Tex->Source.GetSizeY();
		Format = Tex->Source.GetFormat();
		return Tex->Source.GetMipData(Bytes, 0) && Bytes.Num() > 0;
#else
		return false;
#endif
	}

	bool SamplePoint(double XCm, double YCm, double ZCm, bool& OutSheltered, double& OutRoofElevCm,
	                 double* OutTexelCenterXCm = nullptr, double* OutTexelCenterYCm = nullptr) const
	{
		OutSheltered = false;
		OutRoofElevCm = 0.0;
		if (Width <= 0 || Height <= 0 || Bytes.IsEmpty())
		{
			return false;
		}
		const double SpanX = static_cast<double>(BoundsMinMax.Z - BoundsMinMax.X);
		const double SpanY = static_cast<double>(BoundsMinMax.W - BoundsMinMax.Y);
		if (SpanX <= 0.0 || SpanY <= 0.0)
		{
			return false;
		}
		const double U = (XCm - static_cast<double>(BoundsMinMax.X)) / SpanX;
		const double V = (YCm - static_cast<double>(BoundsMinMax.Y)) / SpanY;
		if (U < 0.0 || U > 1.0 || V < 0.0 || V > 1.0)
		{
			return true;
		}
		const int32 Col = FMath::Clamp(FMath::FloorToInt(U * static_cast<double>(Width)), 0, Width - 1);
		const int32 Row = FMath::Clamp(FMath::FloorToInt(V * static_cast<double>(Height)), 0, Height - 1);
		if (OutTexelCenterXCm)
		{
			*OutTexelCenterXCm =
			    static_cast<double>(BoundsMinMax.X) + (static_cast<double>(Col) + 0.5) * (SpanX / Width);
		}
		if (OutTexelCenterYCm)
		{
			*OutTexelCenterYCm =
			    static_cast<double>(BoundsMinMax.Y) + (static_cast<double>(Row) + 0.5) * (SpanY / Height);
		}
		const int64 Idx = static_cast<int64>(Row) * Width + Col;
		if (Format == TSF_BGRA8 && (Idx * 4 + 3) < Bytes.Num())
		{
			const uint8 B = Bytes[Idx * 4 + 0];
			const uint8 G = Bytes[Idx * 4 + 1];
			const uint8 R = Bytes[Idx * 4 + 2];
			OutRoofElevCm = (static_cast<double>(G) * 256.0 + static_cast<double>(B)) * (6000.0 / 65535.0);
			OutSheltered = (R >= 128) && (ZCm <= (OutRoofElevCm - 20.0));
			return true;
		}
		return false;
	}
};

bool FindUnobstructedExteriorApproach(UWorld* World, const AMurimDoorActor* Door, double DistanceCm, FVector& OutCamPos,
                                      FRotator& OutLookRot)
{
	if (!World || !Door || !Door->GetInteractHitBox())
	{
		return false;
	}
	const FVector HitCenter = Door->GetInteractHitBox()->GetComponentLocation();
	const FVector RightAxis = Door->GetActorRightVector();
	for (const double Sign : {1.0, -1.0})
	{
		const FVector Candidate = HitCenter + RightAxis * (Sign * DistanceCm);
		FHitResult BlockHit;
		const bool bBlocked = World->LineTraceSingleByChannel(
		    BlockHit, Candidate, HitCenter - RightAxis * (Sign * 10.0), ECC_MurimGhostCamera);
		if (!bBlocked || BlockHit.GetActor() == Door)
		{
			OutCamPos = Candidate;
			OutLookRot = (HitCenter - Candidate).Rotation();
			return true;
		}
	}
	return false;
}
struct FMurimV3PartitionCache
{
	FString CachedIndexPath;
	TSharedPtr<FJsonObject> RootSummary;
	TMap<FString, TArray<TSharedPtr<FJsonObject>>> RowsByKind;

	void Reset()
	{
		CachedIndexPath.Reset();
		RootSummary.Reset();
		RowsByKind.Reset();
	}
};

FMurimV3PartitionCache& GetMurimV3PartitionCache()
{
	static FMurimV3PartitionCache Cache;
	return Cache;
}

void ClearMurimV3PartitionCache()
{
	GetMurimV3PartitionCache().Reset();
}

bool LoadV3PartitionRows(const FString& KindFilter, TArray<TSharedPtr<FJsonObject>>& OutRows, FAutomationTestBase& Test,
                         TSharedPtr<FJsonObject>* OutRootSummary = nullptr)
{
	const FString IndexPath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::ShuangjinBuildings);
	FMurimV3PartitionCache& Cache = GetMurimV3PartitionCache();
	if (Cache.CachedIndexPath != IndexPath || !Cache.RootSummary.IsValid())
	{
		Cache.Reset();
		TSharedPtr<FJsonObject> RootObj;
		FString LoadWarn;
		if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(IndexPath, MurimDataFiles::ShuangjinBuildings, RootObj,
		                                                     LoadWarn) ||
		    !RootObj.IsValid())
		{
			Test.AddError(TEXT("Failed to load v3 ShuangjinBuildings.json"));
			return false;
		}
		Cache.CachedIndexPath = IndexPath;
		Cache.RootSummary = RootObj;
	}

	const TSharedPtr<FJsonObject>& RootObj = Cache.RootSummary;
	if (OutRootSummary)
	{
		*OutRootSummary = RootObj;
	}
	int32 SchemaVer = 0;
	RootObj->TryGetNumberField(TEXT("schemaVersion"), SchemaVer);
	Test.TestEqual(TEXT("v3 ShuangjinBuildings.json schemaVersion == 3"), SchemaVer, 3);

	if (const TArray<TSharedPtr<FJsonObject>>* CachedRows = Cache.RowsByKind.Find(KindFilter))
	{
		OutRows.Append(*CachedRows);
		return true;
	}

	const TArray<TSharedPtr<FJsonValue>>* PartsArr = nullptr;
	if (!RootObj->TryGetArrayField(TEXT("parts"), PartsArr) || !PartsArr)
	{
		Test.AddError(TEXT("v3 ShuangjinBuildings.json missing parts array"));
		return false;
	}
	FString LoadWarn;
	TArray<TSharedPtr<FJsonObject>> LoadedRows;
	for (const TSharedPtr<FJsonValue>& PartVal : *PartsArr)
	{
		const TSharedPtr<FJsonObject>* PartObj = nullptr;
		if (!PartVal.IsValid() || !PartVal->TryGetObject(PartObj) || !PartObj || !PartObj->IsValid())
		{
			continue;
		}
		FString Kind;
		int32 District = 0;
		int32 Page = 0;
		(*PartObj)->TryGetStringField(TEXT("kind"), Kind);
		(*PartObj)->TryGetNumberField(TEXT("district"), District);
		(*PartObj)->TryGetNumberField(TEXT("page"), Page);
		if (Kind != KindFilter)
		{
			continue;
		}
		const FString PageName = FString::Printf(TEXT("SJ_%s_D%d_%02d.json"), *Kind, District, Page);
		const FString PagePath = UMurimConfigFileLoader::ResolveDataFilePath(PageName);
		TSharedPtr<FJsonObject> PageObj;
		if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(PagePath, PageName, PageObj, LoadWarn) ||
		    !PageObj.IsValid())
		{
			Test.AddError(FString::Printf(TEXT("Failed to load v3 partition %s"), *PageName));
			return false;
		}
		const TArray<TSharedPtr<FJsonValue>>* RowsArr = nullptr;
		if (PageObj->TryGetArrayField(TEXT("rows"), RowsArr) && RowsArr)
		{
			for (const TSharedPtr<FJsonValue>& RowVal : *RowsArr)
			{
				const TSharedPtr<FJsonObject>* RowObj = nullptr;
				if (RowVal.IsValid() && RowVal->TryGetObject(RowObj) && RowObj && RowObj->IsValid())
				{
					LoadedRows.Add(*RowObj);
				}
			}
		}
	}
	Cache.RowsByKind.Add(KindFilter, LoadedRows);
	OutRows.Append(LoadedRows);
	return true;
}

int32 ParseDistrictIndexOneBased(const FString& DistrictIdOrCode)
{
	if (DistrictIdOrCode.StartsWith(TEXT("D")) && DistrictIdOrCode.Len() >= 2 && FChar::IsDigit(DistrictIdOrCode[1]))
	{
		return FCString::Atoi(*DistrictIdOrCode.Mid(1, 1));
	}
	return 0;
}

void AuditV3BuildingsAndSpacesT23(FAutomationTestBase& Test, const TMap<FString, int32>& DoorsPerBuilding,
                                  TArray<FBox>& OutCoverBoxes)
{
	TSharedPtr<FJsonObject> RootSummary;
	TArray<TSharedPtr<FJsonObject>> LotRows;
	TArray<TSharedPtr<FJsonObject>> SpaceRows;
	TArray<TSharedPtr<FJsonObject>> CoverRows;
	TArray<TSharedPtr<FJsonObject>> LinkRows;
	TArray<TSharedPtr<FJsonObject>> ConnRows;
	TArray<TSharedPtr<FJsonObject>> StallRows;
	TArray<TSharedPtr<FJsonObject>> SceneRows;
	if (!LoadV3PartitionRows(TEXT("Lots"), LotRows, Test, &RootSummary) ||
	    !LoadV3PartitionRows(TEXT("Spaces"), SpaceRows, Test) || !LoadV3PartitionRows(TEXT("Cover"), CoverRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Links"), LinkRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Stalls"), StallRows, Test) || !LoadV3PartitionRows(TEXT("Scenes"), SceneRows, Test))
	{
		return;
	}

	if (RootSummary.IsValid())
	{
		auto CheckSummaryField = [&Test, &RootSummary](const TCHAR* Field, int32 Expected)
		{
			int32 Val = 0;
			RootSummary->TryGetNumberField(Field, Val);
			Test.TestEqual(FString::Printf(TEXT("T-ENG-23 Summary %s == %d"), Field, Expected), Val, Expected);
		};
		CheckSummaryField(TEXT("standingBuildingCount"), 463);
		CheckSummaryField(TEXT("modularRoomCount"), 847);
		CheckSummaryField(TEXT("openStorefrontCount"), 186);
		CheckSummaryField(TEXT("openAirStructureCount"), 5);
		CheckSummaryField(TEXT("connectiveCount"), 131);
		CheckSummaryField(TEXT("stallCount"), 290);
		CheckSummaryField(TEXT("sceneCount"), 250);
		CheckSummaryField(TEXT("hubCount"), 16);
		CheckSummaryField(TEXT("berthCount"), 84);
		CheckSummaryField(TEXT("motionCategoryCount"), 16);
	}

	TMap<FString, FString> LotKindById;
	int32 ModularCount = 0;
	int32 LandmarkCount = 0;
	int32 OpenAirCount = 0;
	int32 OpenStorefrontCount = 0;
	int32 WorkingDoorLots = 0;
	int32 StandingByDist[7] = {0};
	TSet<FString> ModularDesigns;
	for (const TSharedPtr<FJsonObject>& Row : LotRows)
	{
		FString Id;
		FString Kind;
		FString DistrictId;
		FString Design;
		FString ApertureKind;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("kind"), Kind);
		Row->TryGetStringField(TEXT("districtId"), DistrictId);
		Row->TryGetStringField(TEXT("design"), Design);
		Row->TryGetStringField(TEXT("apertureKind"), ApertureKind);
		LotKindById.Add(Id, Kind);

		const int32 DIdx = ParseDistrictIndexOneBased(DistrictId);
		if (Kind == TEXT("Modular"))
		{
			++ModularCount;
			ModularDesigns.Add(Design);
			if (DIdx >= 1 && DIdx <= 6)
			{
				++StandingByDist[DIdx];
			}
			if (ApertureKind == TEXT("OpenStorefront"))
			{
				++OpenStorefrontCount;
			}
			else
			{
				++WorkingDoorLots;
				Test.TestTrue(FString::Printf(TEXT("T-ENG-23 WorkingDoor Modular %s has >= 1 door"), *Id),
				              DoorsPerBuilding.FindRef(Id) >= 1);
			}
		}
		else if (Kind == TEXT("Landmark"))
		{
			++LandmarkCount;
			++WorkingDoorLots;
			if (DIdx >= 1 && DIdx <= 6)
			{
				++StandingByDist[DIdx];
			}
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Landmark %s has >= 1 door"), *Id),
			              DoorsPerBuilding.FindRef(Id) >= 1);
		}
		else if (Kind == TEXT("OpenAir"))
		{
			++OpenAirCount;
		}
	}
	Test.TestEqual(TEXT("T-ENG-23 Indexed lots == 468"), LotRows.Num(), 468);
	Test.TestEqual(TEXT("T-ENG-23 Standing buildings == 463"), ModularCount + LandmarkCount, 463);
	Test.TestEqual(TEXT("T-ENG-23 Modular buildings == 456"), ModularCount, 456);
	Test.TestEqual(TEXT("T-ENG-23 Distinct SM_Kit modular designs == 81"), ModularDesigns.Num(), 81);
	const int32 ExpectedKits[7] = {0, 10, 13, 13, 16, 10, 14};
	for (int32 District = 1; District <= 6; ++District)
	{
		for (int32 Index = 1; Index <= ExpectedKits[District]; ++Index)
		{
			const FString Name = FString::Printf(TEXT("SM_Kit_D%d_%02d"), District, Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Placed %s"), *Name), ModularDesigns.Contains(Name));
		}
	}
	for (int32 Index = 14; Index <= 18; ++Index)
	{
		const FString Kit = FString::Printf(TEXT("SM_Kit_D1_%02d"), Index);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Built %s"), *Kit), ModularDesigns.Contains(Kit));
	}
	Test.TestEqual(TEXT("T-ENG-23 Bespoke landmarks == 7"), LandmarkCount, 7);
	Test.TestEqual(TEXT("T-ENG-23 OpenAir structures excluded from standing == 5"), OpenAirCount, 5);
	Test.TestEqual(TEXT("T-ENG-23 OpenStorefront lots == 186"), OpenStorefrontCount, 186);
	Test.TestEqual(TEXT("T-ENG-23 WorkingDoor lots (Modular+Landmark) == 277"), WorkingDoorLots, 277);

	const int32 ExpectedDistStanding[7] = {0, 71, 105, 65, 72, 112, 38};
	for (int32 D = 1; D <= 6; ++D)
	{
		Test.TestEqual(FString::Printf(TEXT("T-ENG-23 District D%d standing count == %d"), D, ExpectedDistStanding[D]),
		               StandingByDist[D], ExpectedDistStanding[D]);
	}

	TSet<FString> ModularPresets;
	int32 ValidClearSpaces = 0;
	int32 ModularRoomCount = 0;
	for (const TSharedPtr<FJsonObject>& Row : SpaceRows)
	{
		FString BuildingId;
		FString Purpose;
		FString Layout;
		Row->TryGetStringField(TEXT("buildingId"), BuildingId);
		Row->TryGetStringField(TEXT("purpose"), Purpose);
		Row->TryGetStringField(TEXT("layout"), Layout);
		const TArray<TSharedPtr<FJsonValue>>* ClearBox = nullptr;
		if (Row->TryGetArrayField(TEXT("clearBoxCm"), ClearBox) && ClearBox && ClearBox->Num() == 6)
		{
			const double SpanX = (*ClearBox)[3]->AsNumber() - (*ClearBox)[0]->AsNumber();
			const double SpanY = (*ClearBox)[4]->AsNumber() - (*ClearBox)[1]->AsNumber();
			const double SpanZ = (*ClearBox)[5]->AsNumber() - (*ClearBox)[2]->AsNumber();
			if (SpanX >= 200.0 - 1e-3 && SpanY >= 200.0 - 1e-3 && SpanZ >= 320.0 - 1e-3)
			{
				++ValidClearSpaces;
			}
		}
		if (LotKindById.FindRef(BuildingId) == TEXT("Modular"))
		{
			++ModularRoomCount;
			if (Layout == TEXT("A") || Layout == TEXT("B") || Layout == TEXT("C") || Layout == TEXT("D"))
			{
				ModularPresets.Add(Purpose + TEXT("_") + Layout);
			}
		}
	}
	Test.TestEqual(TEXT("T-ENG-23 All 64 modular room presets placed"), ModularPresets.Num(), 64);
	Test.TestEqual(TEXT("T-ENG-23 Total rooms == 877"), SpaceRows.Num(), 877);
	Test.TestEqual(TEXT("T-ENG-23 Modular rooms == 847"), ModularRoomCount, 847);
	Test.TestEqual(TEXT("T-ENG-23 All spaces meet >= 200 cm span & >= 320 cm headroom"), ValidClearSpaces,
	               SpaceRows.Num());
	Test.TestTrue(TEXT("T-ENG-23 Connected city links present (>= 440)"), LinkRows.Num() >= 440);
	// One air return per standing building and district, plus ground routes, hubs and canals.
	constexpr int32 ExpectedLinks = MurimConfigLimits::ExpectedStandingBuildings + 6 + 82 + 16 + 3;
	Test.TestEqual(TEXT("T-ENG-23 Indexed city links"), LinkRows.Num(), ExpectedLinks);

	TSet<FString> ConnDesigns;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString Design;
		Row->TryGetStringField(TEXT("design"), Design);
		ConnDesigns.Add(Design);
	}
	Test.TestEqual(TEXT("T-ENG-23 Connectives == 131"), ConnRows.Num(), 131);
	Test.TestEqual(TEXT("T-ENG-23 Connective designs == 68"), ConnDesigns.Num(), 68);

	int32 StallsByDist[7] = {0};
	for (const TSharedPtr<FJsonObject>& Row : StallRows)
	{
		FString DistrictId;
		Row->TryGetStringField(TEXT("districtId"), DistrictId);
		const int32 DIdx = ParseDistrictIndexOneBased(DistrictId);
		if (DIdx >= 1 && DIdx <= 6)
		{
			++StallsByDist[DIdx];
		}
	}
	Test.TestEqual(TEXT("T-ENG-23 Stalls == 290"), StallRows.Num(), 290);
	const int32 ExpectedStalls[7] = {0, 46, 112, 32, 52, 28, 20};
	for (int32 D = 1; D <= 6; ++D)
	{
		Test.TestEqual(FString::Printf(TEXT("T-ENG-23 D%d stalls == %d"), D, ExpectedStalls[D]), StallsByDist[D],
		               ExpectedStalls[D]);
	}

	int32 ScenesByDist[7] = {0};
	for (const TSharedPtr<FJsonObject>& Row : SceneRows)
	{
		FString Id;
		Row->TryGetStringField(TEXT("id"), Id);
		if (Id.StartsWith(TEXT("SCN_D")) && Id.Len() >= 6 && FChar::IsDigit(Id[5]))
		{
			const int32 DIdx = FCString::Atoi(*Id.Mid(5, 1));
			if (DIdx >= 1 && DIdx <= 6)
			{
				++ScenesByDist[DIdx];
			}
		}
	}
	Test.TestEqual(TEXT("T-ENG-23 Scenes == 250"), SceneRows.Num(), 250);
	const int32 ExpectedScenes[7] = {0, 36, 63, 36, 41, 50, 24};
	for (int32 D = 1; D <= 6; ++D)
	{
		Test.TestEqual(FString::Printf(TEXT("T-ENG-23 D%d scenes == %d"), D, ExpectedScenes[D]), ScenesByDist[D],
		               ExpectedScenes[D]);
	}

	int32 HubsByDist[7] = {0};
	int32 HubsTotal = 0;
	for (const TSharedPtr<FJsonObject>& Row : LinkRows)
	{
		FString Kind;
		Row->TryGetStringField(TEXT("kind"), Kind);
		if (Kind == TEXT("hub"))
		{
			++HubsTotal;
			FString OwnerId;
			Row->TryGetStringField(TEXT("ownerId"), OwnerId);
			const int32 DIdx = ParseDistrictIndexOneBased(OwnerId);
			if (DIdx >= 1 && DIdx <= 6)
			{
				++HubsByDist[DIdx];
			}
		}
	}
	Test.TestEqual(TEXT("T-ENG-23 Hub squares == 16"), HubsTotal, 16);
	const int32 ExpectedHubs[7] = {0, 3, 4, 2, 3, 2, 2};
	for (int32 D = 1; D <= 6; ++D)
	{
		Test.TestEqual(FString::Printf(TEXT("T-ENG-23 D%d hubs == %d"), D, ExpectedHubs[D]), HubsByDist[D],
		               ExpectedHubs[D]);
	}

#if WITH_EDITOR
	if (IAssetRegistry* Registry = IAssetRegistry::Get())
	{
		TArray<FAssetData> SjAssets;
		Registry->GetAssetsByPath(FName(TEXT("/Game/Environment/Shuangjin")), SjAssets, true);
		TSet<FName> TradeSet, IntSet, LightSet, TraceSet;
		for (const FAssetData& Asset : SjAssets)
		{
			const FString NameStr = Asset.AssetName.ToString();
			if (NameStr.StartsWith(TEXT("SM_Trade_")))
			{
				TradeSet.Add(Asset.AssetName);
			}
			else if (NameStr.StartsWith(TEXT("SM_Int_")))
			{
				IntSet.Add(Asset.AssetName);
			}
			else if (NameStr.StartsWith(TEXT("SM_Light_")))
			{
				LightSet.Add(Asset.AssetName);
			}
			else if (NameStr.StartsWith(TEXT("SM_Trace_")))
			{
				TraceSet.Add(Asset.AssetName);
			}
		}
		Test.TestEqual(TEXT("T-ENG-23 Countable SM_Trade_* == 363"), TradeSet.Num(), 363);
		for (const TCHAR* Name : {TEXT("SM_Trade_Freight_41"), TEXT("SM_Trade_Freight_42"), TEXT("SM_Trade_Freight_43"),
		                          TEXT("SM_Trade_Sign_43"), TEXT("SM_Trade_Sign_44"), TEXT("SM_Trade_Sign_45"),
		                          TEXT("SM_Trade_Sign_46"), TEXT("SM_Trade_Domestic_29"), TEXT("SM_Trade_Freight_44"),
		                          TEXT("SM_Trade_Freight_45"), TEXT("SM_Trade_Sign_47"), TEXT("SM_Trade_Sign_48"),
		                          TEXT("SM_Trade_Sign_49"), TEXT("SM_Trade_Sign_50"), TEXT("SM_Trade_Sign_51")})
		{
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), Name), TradeSet.Contains(FName(Name)));
		}
		for (int32 Index = 52; Index <= 62; ++Index)
		{
			const FString Name = FString::Printf(TEXT("SM_Trade_Sign_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Name), TradeSet.Contains(FName(*Name)));
		}
		Test.TestEqual(TEXT("T-ENG-23 Countable SM_Int_* == 233"), IntSet.Num(), 233);
		for (int32 Index = 49; Index <= 65; ++Index)
		{
			const FString Furniture = FString::Printf(TEXT("SM_Int_Furniture_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Furniture), IntSet.Contains(FName(*Furniture)));
		}
		for (int32 Index = 49; Index <= 62; ++Index)
		{
			const FString Decor = FString::Printf(TEXT("SM_Int_Decor_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Decor), IntSet.Contains(FName(*Decor)));
		}
		for (int32 Index = 1; Index <= 35; ++Index)
		{
			const FString Name = FString::Printf(TEXT("SM_Int_Registry_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Name), IntSet.Contains(FName(*Name)));
		}
		for (int32 Index = 1; Index <= 45; ++Index)
		{
			const FString Name = FString::Printf(TEXT("SM_Int_Atelier_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Name), IntSet.Contains(FName(*Name)));
		}
		auto CheckFamily = [&Test](const TSet<FName>& Assets, const TCHAR* Prefix, int32 Last)
		{
			for (int32 Index = 1; Index <= Last; ++Index)
			{
				const FString Name = FString::Printf(TEXT("%s_%02d"), Prefix, Index);
				Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Name), Assets.Contains(FName(*Name)));
			}
		};
		CheckFamily(IntSet, TEXT("SM_Int_CrestCraft"), 13);
		CheckFamily(TradeSet, TEXT("SM_Trade_CrestWork"), 7);
		CheckFamily(TradeSet, TEXT("SM_Trade_CrestSign"), 3);
		CheckFamily(TradeSet, TEXT("SM_Trade_Persimmon"), 4);
		CheckFamily(TradeSet, TEXT("SM_Trade_Orchard"), 5);
		CheckFamily(TradeSet, TEXT("SM_Trade_Harvest"), 6);
		CheckFamily(IntSet, TEXT("SM_Int_Weaving"), 6);
		CheckFamily(IntSet, TEXT("SM_Int_SilkShop"), 7);
		CheckFamily(TradeSet, TEXT("SM_Trade_SilkBanner"), 2);
		Test.TestEqual(TEXT("T-ENG-23 Countable SM_Light_* == 24"), LightSet.Num(), 24);
		Test.TestEqual(TEXT("T-ENG-23 Countable SM_Trace_* == 194"), TraceSet.Num(), 194);
		for (int32 Index = 33; Index <= 50; ++Index)
		{
			const FString Name = FString::Printf(TEXT("SM_Trace_Wear_%02d"), Index);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-23 Registered %s"), *Name), TraceSet.Contains(FName(*Name)));
		}
		const int32 Counted = TradeSet.Num() + IntSet.Num() + LightSet.Num() + TraceSet.Num();
		Test.TestTrue(TEXT("T-ENG-23 Retain at least 609 v0.2.17 countable variants"), Counted >= 609);
		Test.TestEqual(TEXT("T-ENG-23 Total distinct countable variants == 814"), Counted, 814);
	}
#endif

	for (const TSharedPtr<FJsonObject>& Row : CoverRows)
	{
		const TArray<TSharedPtr<FJsonValue>>* BoxArr = nullptr;
		if (Row->TryGetArrayField(TEXT("boxCm"), BoxArr) && BoxArr && BoxArr->Num() == 6)
		{
			OutCoverBoxes.Add(FBox(FVector((*BoxArr)[0]->AsNumber() + 15.0, (*BoxArr)[1]->AsNumber() + 15.0,
			                               (*BoxArr)[2]->AsNumber() + 5.0),
			                       FVector((*BoxArr)[3]->AsNumber() - 15.0, (*BoxArr)[4]->AsNumber() - 15.0,
			                               (*BoxArr)[5]->AsNumber() - 15.0)));
		}
	}
}

void AuditPlacedCityActorsT23(FAutomationTestBase& Test, UWorld* World, const TArray<FBox>& CoverBoxes)
{
	int32 LandmarkActorsFound = 0;
	int32 SignalTowerBeaconFound = 0;
	int32 SignalTowerHighBeaconFound = 0;
	TSet<FString> FoundInteriorMeshes;
	int32 IndoorFloraCount = 0;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		TArray<UStaticMeshComponent*> Comps;
		Actor->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (!Mesh)
			{
				continue;
			}
			const FString MeshName = Mesh->GetName();
			if (MeshName.StartsWith(TEXT("SM_Landmark_")))
			{
				++LandmarkActorsFound;
			}
			else if (MeshName.StartsWith(TEXT("SM_Light_SignalBeacon_")))
			{
				if (const UInstancedStaticMeshComponent* BeaconIsm = Cast<UInstancedStaticMeshComponent>(Comp))
				{
					const int32 BeaconCount = BeaconIsm->GetInstanceCount();
					SignalTowerBeaconFound += BeaconCount;
					for (int32 Bi = 0; Bi < BeaconCount; ++Bi)
					{
						FTransform BeaconXf;
						BeaconIsm->GetInstanceTransform(Bi, BeaconXf, true);
						if (BeaconXf.GetLocation().Z >= 4395.0)
						{
							++SignalTowerHighBeaconFound;
						}
					}
				}
				else
				{
					++SignalTowerBeaconFound;
					if (Comp->GetComponentLocation().Z >= 4395.0)
					{
						++SignalTowerHighBeaconFound;
					}
				}
			}
			else if (MeshName.StartsWith(TEXT("SM_Int_")))
			{
				FoundInteriorMeshes.Add(MeshName);
			}

			const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp);
			if (!Ism)
			{
				continue;
			}
			const FString Path = Mesh->GetPathName();
			if (!Path.Contains(TEXT("/Foliage/")) && !Path.Contains(TEXT("/Aquatic/")) &&
			    !MeshName.Contains(TEXT("SM_Debris_Fern")))
			{
				continue;
			}
			const int32 Count = Ism->GetInstanceCount();
			for (int32 I = 0; I < Count; ++I)
			{
				FTransform Xf;
				Ism->GetInstanceTransform(I, Xf, true);
				for (const FBox& BBox : CoverBoxes)
				{
					if (BBox.IsInside(Xf.GetLocation()))
					{
						++IndoorFloraCount;
						break;
					}
				}
			}
		}
	}
	Test.TestTrue(TEXT("T-ENG-23 Landmark Ext/Int meshes placed >= 16"), LandmarkActorsFound >= 16);
	Test.TestTrue(TEXT("T-ENG-23 Signal Tower beacon mesh placed"), SignalTowerBeaconFound >= 1);
	Test.TestTrue(TEXT("T-ENG-23 Signal Tower beacon exposed at +44 m (Z >= 4395 cm)"),
	              SignalTowerHighBeaconFound >= 1);
	Test.TestTrue(TEXT("T-ENG-23 SJ021 SM_Int_* interior meshes placed (>= 16)"), FoundInteriorMeshes.Num() >= 16);
	Test.TestEqual(TEXT("T-ENG-23 Zero outdoor flora instances inside buildings"), IndoorFloraCount, 0);
}
} // namespace

// T-ENG-23: Shuangjin SJ0220 enterability for 463 buildings, 186 open storefronts, 7 landmarks (Signal Tower +44 m),
// and 814 countable variants.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinEnterabilityLandmarksAuditT23Test,
                                 "MurimGame.Integration.T_ENG_23_ShuangjinEnterabilityLandmarksAndPresets",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinEnterabilityLandmarksAuditT23Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TMap<FString, int32> DoorsPerBuilding;
	for (const AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
	{
		if (Door)
		{
			DoorsPerBuilding.FindOrAdd(Door->GetBuildingId())++;
			TestTrue(FString::Printf(TEXT("T-ENG-23 Door %s clear opening >= 160 cm"), *Door->GetDoorId()),
			         Door->GetClearOpeningCm() >= 160.0 - 1e-3);
		}
	}

	TArray<FBox> CoverBoxes;
	AuditV3BuildingsAndSpacesT23(*this, DoorsPerBuilding, CoverBoxes);
	AuditPlacedCityActorsT23(*this, Refs.World, CoverBoxes);

	FHitResult SkyHit;
	const bool bDeckSkyBlocked = Refs.World->LineTraceSingleByChannel(
	    SkyHit, FVector(-5760.0, 22160.0, 4520.0), FVector(-5760.0, 22160.0, 15000.0), ECC_MurimGhostCamera);
	TestFalse(TEXT("T-ENG-23 Signal Tower +44 m lookout deck is open to the sky"), bDeckSkyBlocked);

	return !HasAnyErrors();
}

// T-ENG-24: Working doors runtime audit across all 441 AMurimDoorActors in L_Shuangjin (64 in D3, 109 in D5) + zero
// [E] on storefronts/stalls/vessels.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinWorkingDoorsRuntimeAuditT24Test,
                                 "MurimGame.Integration.T_ENG_24_ShuangjinWorkingDoorsRuntimeAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinWorkingDoorsRuntimeAuditT24Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TArray<FMurimDoorInstanceSpec> DoorSpecs;
	TestTrue(TEXT("T-ENG-24 Loaded ShuangjinDoors.json"), UMurimConfigFileLoader::LoadShuangjinDoorsConfig(DoorSpecs));
	TestEqual(TEXT("T-ENG-24 v3 ShuangjinDoors.json count == 441"), DoorSpecs.Num(),
	          MurimConfigLimits::ExpectedWorkingDoors);
	TestEqual(TEXT("T-ENG-24 DoorRegistry live door count matches v3 manifest"), Refs.DoorRegistry->GetDoorCount(),
	          DoorSpecs.Num());

	TMap<FString, FMurimDoorInstanceSpec> SpecById;
	int32 D3SpecDoorCount = 0;
	int32 D5SpecDoorCount = 0;
	for (const FMurimDoorInstanceSpec& Spec : DoorSpecs)
	{
		SpecById.Add(Spec.DoorId, Spec);
		if (Spec.BuildingId.StartsWith(TEXT("BLD_D3_")) || Spec.BuildingId == TEXT("LM_CustomsHouse") ||
		    Spec.BuildingId == TEXT("LM_PortGuildhall"))
		{
			++D3SpecDoorCount;
		}
		if (Spec.BuildingId.StartsWith(TEXT("BLD_D5_")))
		{
			++D5SpecDoorCount;
		}
	}
	TestEqual(TEXT("T-ENG-24 D3 working doors in ShuangjinDoors.json == 64"), D3SpecDoorCount, 64);
	TestEqual(TEXT("T-ENG-24 D5 working doors in ShuangjinDoors.json == 109"), D5SpecDoorCount, 109);
	int32 D3LiveDoorCount = 0;
	int32 D5LiveDoorCount = 0;
	for (AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
	{
		if (!Door)
		{
			continue;
		}
		const FString& DoorId = Door->GetDoorId();
		if (DoorId.StartsWith(TEXT("BLD_D3_")) || DoorId.StartsWith(TEXT("LM_CustomsHouse_")) ||
		    DoorId.StartsWith(TEXT("LM_PortGuildhall_")))
		{
			++D3LiveDoorCount;
		}
		if (DoorId.StartsWith(TEXT("BLD_D5_")))
		{
			++D5LiveDoorCount;
		}
	}
	TestEqual(TEXT("T-ENG-24 D3 live registered doors == 64"), D3LiveDoorCount, 64);
	TestEqual(TEXT("T-ENG-24 D5 live registered doors == 109"), D5LiveDoorCount, 109);

	Refs.UI->GetTitleScreenWidget()->ClickStart();
	TestEqual(TEXT("T-ENG-24 Entered LiveCity"), static_cast<uint8>(Refs.GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	AMurimDoorActor* VariantSamples[4] = {nullptr, nullptr, nullptr, nullptr};
	for (AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
	{
		if (!Door)
		{
			continue;
		}
		TestTrue(FString::Printf(TEXT("T-ENG-24 Door %s starts Closed"), *Door->GetDoorId()),
		         Door->GetDoorModel().IsFullyClosed());
		if (const FMurimDoorInstanceSpec* Expected = SpecById.Find(Door->GetDoorId()))
		{
			TestEqual(FString::Printf(TEXT("T-ENG-24 Door %s resolved variant matches ShuangjinDoors.json"),
			                          *Door->GetDoorId()),
			          static_cast<uint8>(Door->GetDoorVariant()), static_cast<uint8>(Expected->Variant));
		}

		const int32 VIdx = FMath::Clamp(static_cast<int32>(Door->GetDoorVariant()), 0, 3);
		if (!VariantSamples[VIdx])
		{
			FVector DummyPos;
			FRotator DummyRot;
			if (FindUnobstructedExteriorApproach(Refs.World, Door, 150.0, DummyPos, DummyRot))
			{
				VariantSamples[VIdx] = Door;
			}
		}

		if (Door->GetPrimaryLeafMesh())
		{
			const FVector S = Door->GetPrimaryLeafMesh()->GetRelativeScale3D();
			TestTrue(FString::Printf(TEXT("T-ENG-24 Door %s primary leaf positive scale (1,1,1)"), *Door->GetDoorId()),
			         S.X > 0.9 && S.Y > 0.9 && S.Z > 0.9);
		}
		if (Door->GetDoorVariant() == EMurimDoorVariant::DoubleHinged ||
		    Door->GetDoorVariant() == EMurimDoorVariant::CourtyardGate)
		{
			const UStaticMeshComponent* SecMesh = Door->GetSecondaryLeafMesh();
			TestTrue(FString::Printf(TEXT("T-ENG-24 Paired door %s secondary leaf mesh & positive scale (1,1,1)"),
			                         *Door->GetDoorId()),
			         SecMesh && SecMesh->GetStaticMesh() != nullptr && SecMesh->IsVisible() &&
			             SecMesh->GetRelativeScale3D().X > 0.9 && SecMesh->GetRelativeScale3D().Y > 0.9 &&
			             SecMesh->GetRelativeScale3D().Z > 0.9);
			if (const USceneComponent* SecPivot = Door->GetSecondaryLeafPivot())
			{
				const double YawDelta = FMath::Abs(FMath::UnwindDegrees(SecPivot->GetRelativeRotation().Yaw - 180.0));
				TestTrue(FString::Printf(TEXT("T-ENG-24 Paired door %s opposite jamb 180 deg yaw"), *Door->GetDoorId()),
				         YawDelta < 1.0);
			}
		}
	}

	for (int32 VIdx = 0; VIdx < 4; ++VIdx)
	{
		AMurimDoorActor* Door = VariantSamples[VIdx];
		TestNotNull(FString::Printf(TEXT("T-ENG-24 Sample door found for variant %d"), VIdx), Door);
		if (!Door)
		{
			continue;
		}

		FVector ExtPos;
		FRotator ExtRot;
		TestTrue(FString::Printf(TEXT("T-ENG-24 Found approach for door %s"), *Door->GetDoorId()),
		         FindUnobstructedExteriorApproach(Refs.World, Door, 150.0, ExtPos, ExtRot));

		// 1. Two-step wall-occluded trace: wall between camera and door blocks ECC_MurimInteractable targeting
		const FVector HitCenter = Door->GetInteractHitBox()->GetComponentLocation();
		const FVector MidPoint = (ExtPos + HitCenter) * 0.5;
		AStaticMeshActor* OccluderWall =
		    Refs.World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), MidPoint, ExtRot);
		if (OccluderWall && OccluderWall->GetStaticMeshComponent())
		{
			UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
			FinishIntegrationStaticMeshCompilation(CubeMesh);
			OccluderWall->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
			OccluderWall->GetStaticMeshComponent()->SetStaticMesh(CubeMesh);
			OccluderWall->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			OccluderWall->SetActorScale3D(FVector(0.4, 3.0, 4.0));
		}
		Refs.GhostCamera->SetCameraPoseForPlaytest(ExtPos.X, ExtPos.Y, ExtPos.Z, ExtRot.Yaw, ExtRot.Pitch);
		const FMurimDoorTargetInfo OccludedTarget = Refs.GhostCamera->GetDoorTargetInfo();
		TestFalse(FString::Printf(TEXT("T-ENG-24 Wall-occluded trace does not target door %s"), *Door->GetDoorId()),
		          OccludedTarget.bHasTarget && OccludedTarget.DoorId == Door->GetDoorId());
		if (OccluderWall)
		{
			OccluderWall->Destroy();
		}

		// 2. Direct targeting + Open + mid-motion reversal (EC-7) + fly-through
		Refs.GhostCamera->SetCameraPoseForPlaytest(ExtPos.X, ExtPos.Y, ExtPos.Z, ExtRot.Yaw, ExtRot.Pitch);
		const FMurimDoorTargetInfo DirectTarget = Refs.GhostCamera->GetDoorTargetInfo();
		TestTrue(FString::Printf(TEXT("T-ENG-24 Direct trace targets door %s"), *Door->GetDoorId()),
		         DirectTarget.bHasTarget && DirectTarget.DoorId == Door->GetDoorId());
		TestTrue(FString::Printf(TEXT("T-ENG-24 TriggerInteractDoor opens %s"), *Door->GetDoorId()),
		         Refs.PC->TriggerInteractDoor());
		for (int32 Step = 0; Step < 25; ++Step)
		{
			Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
		}
		TestTrue(FString::Printf(TEXT("T-ENG-24 Door %s fully Open (OpenAmount01 > 0.99)"), *Door->GetDoorId()),
		         Door->GetDoorModel().GetOpenAmount01() > 0.99);

		// Sweep ghost camera into threshold center and out the opposite side cleanly
		const FVector OppositeSide = HitCenter + (HitCenter - ExtPos);
		Refs.GhostCamera->SetCameraPoseForPlaytest(ExtPos.X, ExtPos.Y, ExtPos.Z, ExtRot.Yaw, ExtRot.Pitch);
		FHitResult PassHit;
		const bool bPassBlocked =
		    Refs.World->SweepSingleByChannel(PassHit, ExtPos, OppositeSide, FQuat::Identity, ECC_MurimGhostCamera,
			                                 FCollisionShape::MakeSphere(static_cast<float>(
		                                         Refs.GhostCamera->GetCameraConfig().CollisionSphereRadiusCm)));
		TestFalse(FString::Printf(TEXT("T-ENG-24 Camera sweeps freely through open door %s"), *Door->GetDoorId()),
		          bPassBlocked && PassHit.GetActor() == Door);

		// Mid-motion reversal: initiate close, step 0.20 s, then press E to reverse smoothly to Open
		Refs.GhostCamera->SetCameraPoseForPlaytest(ExtPos.X, ExtPos.Y, ExtPos.Z, ExtRot.Yaw, ExtRot.Pitch);
		Refs.PC->TriggerInteractDoor();
		Refs.DoorRegistry->StepAllDoors(0.20f, false, Refs.GhostCamera, 18.0);
		const double MidStrokeAmount = Door->GetDoorModel().GetOpenAmount01();
		TestTrue(FString::Printf(TEXT("T-ENG-24 Mid-close %s OpenAmount01 in (0.05, 0.98)"), *Door->GetDoorId()),
		         MidStrokeAmount > 0.05 && MidStrokeAmount < 0.98);
		Refs.PC->TriggerInteractDoor();
		const double ReverseBefore = Door->GetDoorModel().GetOpenAmount01();
		TestTrue(FString::Printf(TEXT("T-ENG-24 Reversal does not snap instantaneously on %s"), *Door->GetDoorId()),
		         FMath::IsNearlyEqual(ReverseBefore, MidStrokeAmount, 1e-4));
		for (int32 Step = 0; Step < 25; ++Step)
		{
			Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
		}
		TestTrue(FString::Printf(TEXT("T-ENG-24 Door %s finishes reversed Open"), *Door->GetDoorId()),
		         Door->GetDoorModel().GetOpenAmount01() > 0.99);
	}

	// 3. Reach boundary +/- 1 cm around 350 cm + dual-side close-nudge & blocked-exit fallback (EC-6, §2.3)
	if (AMurimDoorActor* Sample = VariantSamples[0])
	{
		const UBoxComponent* HitBox = Sample->GetInteractHitBox();
		const FVector HitCenter = HitBox->GetComponentLocation();
		const FVector OutAxis = Sample->GetActorRightVector().GetSafeNormal();
		const FVector BoxExtent = HitBox->GetScaledBoxExtent();
		const FTransform BoxXf = HitBox->GetComponentTransform();
		const double HalfThicknessAlongOut =
		    FMath::Abs(FVector::DotProduct(BoxXf.GetUnitAxis(EAxis::X), OutAxis)) * BoxExtent.X +
		    FMath::Abs(FVector::DotProduct(BoxXf.GetUnitAxis(EAxis::Y), OutAxis)) * BoxExtent.Y +
		    FMath::Abs(FVector::DotProduct(BoxXf.GetUnitAxis(EAxis::Z), OutAxis)) * BoxExtent.Z;
		const FVector HitSurface = HitCenter + OutAxis * HalfThicknessAlongOut;

		// Reach boundary +/- 1 cm check from interactable surface (349 cm hits vs 351 cm misses)
		const FVector NearReach = HitSurface + OutAxis * 349.0;
		const FVector FarReach = HitSurface + OutAxis * 351.0;
		const FRotator LookToDoor = (HitCenter - NearReach).Rotation();
		Refs.GhostCamera->SetCameraPoseForPlaytest(NearReach.X, NearReach.Y, NearReach.Z, LookToDoor.Yaw,
		                                           LookToDoor.Pitch);
		const FMurimDoorTargetInfo NearTarget = Refs.GhostCamera->GetDoorTargetInfo();
		Refs.GhostCamera->SetCameraPoseForPlaytest(FarReach.X, FarReach.Y, FarReach.Z, LookToDoor.Yaw,
		                                           LookToDoor.Pitch);
		const FMurimDoorTargetInfo FarTarget = Refs.GhostCamera->GetDoorTargetInfo();
		TestTrue(TEXT("T-ENG-24 Reach boundary 349 cm targets door"),
		         NearTarget.bHasTarget && NearTarget.DoorId == Sample->GetDoorId());
		TestFalse(TEXT("T-ENG-24 Reach boundary 351 cm out of reach"),
		          FarTarget.bHasTarget && FarTarget.DoorId == Sample->GetDoorId());

		// Dual-side swept occupancy nudge (+Y and -Y sides)
		for (const double SideSign : {1.0, -1.0})
		{
			if (!Sample->GetDoorModel().IsFullyOpen())
			{
				Sample->ToggleDoor(Refs.GhostCamera);
				for (int32 Step = 0; Step < 25; ++Step)
				{
					Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
				}
			}
			const FVector SidePos = HitCenter + OutAxis * (SideSign * 8.0);
			Refs.GhostCamera->SetCameraPoseForPlaytest(SidePos.X, SidePos.Y, SidePos.Z, OutAxis.Rotation().Yaw, 0.0);
			Sample->ToggleDoor(Refs.GhostCamera);
			Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera,
			                                Refs.GhostCamera->GetCameraConfig().DoorNudgeMarginCm);
			TestTrue(
			    FString::Printf(TEXT("T-ENG-24 Closing door nudges occupying camera clear on side %.0f"), SideSign),
			    FVector::Dist(Refs.GhostCamera->GetActorLocation(), HitCenter) >= 30.0);
		}

		// Reset open, block +OutAxis exit side with a solid cube wall, close again -> lateral/opposite fallback without
		// penetration
		for (int32 Step = 0; Step < 25; ++Step)
		{
			Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
		}
		Sample->ToggleDoor(Refs.GhostCamera);
		for (int32 Step = 0; Step < 25; ++Step)
		{
			Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
		}
		const FVector WallPos = HitCenter + OutAxis * 70.0;
		AStaticMeshActor* BackWall =
		    Refs.World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), WallPos, OutAxis.Rotation());
		if (BackWall && BackWall->GetStaticMeshComponent())
		{
			UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
			FinishIntegrationStaticMeshCompilation(CubeMesh);
			BackWall->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
			BackWall->GetStaticMeshComponent()->SetStaticMesh(CubeMesh);
			BackWall->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			BackWall->SetActorScale3D(FVector(0.3, 4.0, 4.0));
		}
		const FVector PinPos = HitCenter + OutAxis * 12.0;
		Refs.GhostCamera->SetCameraPoseForPlaytest(PinPos.X, PinPos.Y, PinPos.Z, OutAxis.Rotation().Yaw, 0.0);
		Sample->ToggleDoor(Refs.GhostCamera);
		Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera,
		                                Refs.GhostCamera->GetCameraConfig().DoorNudgeMarginCm);
		const FVector FallbackPos = Refs.GhostCamera->GetActorLocation();
		TestTrue(TEXT("T-ENG-24 Close-nudge with exit wall moves camera safely without penetrating wall"),
		         FVector::Dist(FallbackPos, PinPos) >= 10.0 && FVector::Dist(FallbackPos, WallPos) >= 40.0);
		if (BackWall)
		{
			BackWall->Destroy();
		}
	}

	// 4. Pass Time (+3h) preserves open door states (EC-12)
	AMurimDoorActor* PreservedDoor = VariantSamples[1] ? VariantSamples[1] : VariantSamples[0];
	TestNotNull(TEXT("T-ENG-24 Preserved door for PassTime valid"), PreservedDoor);
	if (PreservedDoor)
	{
		if (PreservedDoor->GetDoorModel().IsFullyClosed())
		{
			PreservedDoor->ToggleDoor(Refs.GhostCamera);
			for (int32 Step = 0; Step < 25; ++Step)
			{
				Refs.DoorRegistry->StepAllDoors(0.05f, false, Refs.GhostCamera, 18.0);
			}
		}
		TestTrue(TEXT("T-ENG-24 Door open prior to Pass Time"), PreservedDoor->GetDoorModel().GetOpenAmount01() > 0.99);

		Refs.GM->OpenPassTimeModal();
		UMurimPassTimeModalWidget* PassTime = Refs.UI->GetPassTimeModalWidget();
		TestNotNull(TEXT("T-ENG-24 PassTimeModalWidget valid"), PassTime);
		if (PassTime)
		{
			PassTime->SelectCustomHours(3);
			PassTime->ClickConfirm();
		}
		for (int32 Step = 0; Step < 14; ++Step)
		{
			Refs.UI->Tick(0.05f);
			Refs.TW->Tick(0.05f);
		}
		TestTrue(TEXT("T-ENG-24 Open door preserved after Pass Time (EC-12)"),
		         PreservedDoor->GetDoorModel().GetOpenAmount01() > 0.99);
	}

	// 5. Return to Title -> Start resets all 339/339 doors to Closed (EC-16)
	Refs.GM->HandleEscapePressed();
	Refs.UI->GetPauseMenuWidget()->ClickReturnToTitle();
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	for (const AMurimDoorActor* Door : Refs.DoorRegistry->GetRegisteredDoors())
	{
		TestTrue(FString::Printf(TEXT("T-ENG-24 Door %s reset to Closed on restart"), *Door->GetDoorId()),
		         Door->GetDoorModel().IsFullyClosed());
	}

	// 6. Open storefronts, trade stalls, and moored vessels never raise [E] interact targets
	struct FNonDoorSample
	{
		FString Label;
		bool bFound = false;
		FVector Origin = FVector::ZeroVector;
	};
	FNonDoorSample NonDoors[4] = {{TEXT("SM_Storefront_ArcadeBay_01")},
	                              {TEXT("SM_Storefront_FoldedShutter_01")},
	                              {TEXT("SM_Trade_Stall_")},
	                              {TEXT("AMurimBerthActor")}};
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		if (const AMurimBerthActor* Berth = Cast<AMurimBerthActor>(Actor))
		{
			if (!NonDoors[3].bFound && Berth->GetStationaryEnvelopeCollision())
			{
				NonDoors[3].bFound = true;
				NonDoors[3].Origin = Berth->GetStationaryEnvelopeCollision()->Bounds.Origin;
			}
			continue;
		}
		TArray<UStaticMeshComponent*> Comps;
		Actor->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (!Mesh)
			{
				continue;
			}
			const FString MName = Mesh->GetName();
			FVector SamplePos = Comp->Bounds.Origin;
			if (const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp))
			{
				if (Ism->GetInstanceCount() > 0)
				{
					FTransform Xf;
					Ism->GetInstanceTransform(0, Xf, true);
					SamplePos = Xf.GetLocation() + FVector(0.0, 0.0, 120.0);
				}
			}
			for (int32 K = 0; K < 3; ++K)
			{
				if (!NonDoors[K].bFound && MName.StartsWith(NonDoors[K].Label))
				{
					// Pick a component whose sample point is not inside/directly in front of a door interact box
					FHitResult DoorHit;
					const FVector ProbeStart = SamplePos + FVector(-140.0, 0.0, 0.0);
					const bool bHitsDoor = Refs.World->LineTraceSingleByChannel(
					    DoorHit, ProbeStart, ProbeStart + FVector(320.0, 0.0, 0.0), ECC_MurimInteractable);
					if (!bHitsDoor)
					{
						NonDoors[K].bFound = true;
						NonDoors[K].Origin = SamplePos;
					}
				}
			}
		}
	}
	for (const FNonDoorSample& Sample : NonDoors)
	{
		TestTrue(FString::Printf(TEXT("T-ENG-24 Found non-door sample %s"), *Sample.Label), Sample.bFound);
		if (Sample.bFound)
		{
			const FVector CamPos = Sample.Origin + FVector(-140.0, 0.0, 0.0);
			const FRotator LookRot = (Sample.Origin - CamPos).Rotation();
			Refs.GhostCamera->SetCameraPoseForPlaytest(CamPos.X, CamPos.Y, CamPos.Z, LookRot.Yaw, LookRot.Pitch);
			const FMurimDoorTargetInfo NonDoorTarget = Refs.GhostCamera->GetDoorTargetInfo();
			TestFalse(FString::Printf(TEXT("T-ENG-24 %s raises zero [E] interact prompt"), *Sample.Label),
			          NonDoorTarget.bHasTarget);
		}
	}

	return !HasAnyErrors();
}

namespace
{
void AuditD2ConnectiveSheltersT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid)
{
	TArray<TSharedPtr<FJsonObject>> ConnRows;
	if (!LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test))
	{
		return;
	}
	int32 D2ShelteredArcades = 0;
	int32 D2ExposedConnectives = 0;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString Id, Design;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("design"), Design);
		const TArray<TSharedPtr<FJsonValue>>* Ctr = nullptr;
		if (!Id.StartsWith(TEXT("CONN_D2_")) || !Row->TryGetArrayField(TEXT("centerCm"), Ctr) || !Ctr || Ctr->Num() < 3)
		{
			continue;
		}
		const double X = (*Ctr)[0]->AsNumber();
		const double Y = (*Ctr)[1]->AsNumber();
		const double Z = (*Ctr)[2]->AsNumber() + 120.0;
		if (Design.Contains(TEXT("MarketArcade")))
		{
			++D2ShelteredArcades;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 D2 covered connective %s sheltered"), *Id),
			              Grid.IsPointSheltered(X, Y, Z));
		}
		else
		{
			++D2ExposedConnectives;
			Test.TestFalse(FString::Printf(TEXT("T-ENG-25 D2 unroofed connective %s exposed"), *Id),
			               Grid.IsPointSheltered(X, Y, Z));
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 Audited all 6 D2 covered arcades/pavilion"), D2ShelteredArcades, 6);
	Test.TestEqual(TEXT("T-ENG-25 Audited all 24 D2 unroofed connectives exposed"), D2ExposedConnectives, 24);
}

void AuditD2LinkExposureT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid)
{
	TArray<TSharedPtr<FJsonObject>> LinkRows;
	if (!LoadV3PartitionRows(TEXT("Links"), LinkRows, Test))
	{
		return;
	}
	int32 D2Bridges = 0;
	int32 D2WaterStairs = 0;
	for (const TSharedPtr<FJsonObject>& Row : LinkRows)
	{
		FString Id, Kind, OwnerId;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("kind"), Kind);
		Row->TryGetStringField(TEXT("ownerId"), OwnerId);
		const bool bIsD2 = (OwnerId == TEXT("D2")) || Id.StartsWith(TEXT("LNK_D2_")) ||
		                   Id == TEXT("LNK_Port_WaterStair_02") || Id == TEXT("LNK_Port_BridgeCrossMid") ||
		                   Id == TEXT("LNK_Port_BridgeNorthEast") || Id == TEXT("LNK_Port_BridgeNorthWest") ||
		                   Id == TEXT("LNK_Port_BridgeSouthEast") || Id == TEXT("LNK_Port_TimberCrossSouth");
		const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
		if (!bIsD2 || (Kind != TEXT("bridge") && Kind != TEXT("stair")) ||
		    !Row->TryGetArrayField(TEXT("pointsCm"), Pts) || !Pts || Pts->Num() < 2)
		{
			continue;
		}
		const TArray<TSharedPtr<FJsonValue>>* P0 = nullptr;
		const TArray<TSharedPtr<FJsonValue>>* P1 = nullptr;
		if (!(*Pts)[0]->TryGetArray(P0) || !(*Pts).Last()->TryGetArray(P1) || !P0 || !P1 || P0->Num() < 3 ||
		    P1->Num() < 3)
		{
			continue;
		}
		const double Mx = 0.5 * ((*P0)[0]->AsNumber() + (*P1)[0]->AsNumber());
		const double My = 0.5 * ((*P0)[1]->AsNumber() + (*P1)[1]->AsNumber());
		const double Mz = 0.5 * ((*P0)[2]->AsNumber() + (*P1)[2]->AsNumber()) + 120.0;
		Test.TestFalse(FString::Printf(TEXT("T-ENG-25 D2 %s %s exposed"), *Kind, *Id),
		               Grid.IsPointSheltered(Mx, My, Mz));
		if (Kind == TEXT("bridge"))
		{
			++D2Bridges;
		}
		else
		{
			++D2WaterStairs;
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 Audited all 5 D2 canal bridges exposed"), D2Bridges, 5);
	Test.TestEqual(TEXT("T-ENG-25 Audited both D2 water stairs exposed"), D2WaterStairs, 2);
}

void AuditD2ShelterThresholdsT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid,
                                 const FMurimDryMaskSamplerT25& DryMask,
                                 const TArray<FMurimBuildingShelterSpec>& CoverBoxes)
{
	int32 D2CoverCount = 0;
	int32 D2BoatShedsSheltered = 0;
	bool bAuditedConnD2022 = false;
	for (const FMurimBuildingShelterSpec& Box : CoverBoxes)
	{
		if (Box.Id.Contains(TEXT("_D2_")) || Box.Id.Contains(TEXT("LM_CanalWarehouse")))
		{
			++D2CoverCount;
		}
		if (Box.Id == TEXT("COV_OA_D2_01") || Box.Id == TEXT("COV_OA_D2_02"))
		{
			const double Mx = (Box.MinXCm + Box.MaxXCm) * 0.5;
			const double My = (Box.MinYCm + Box.MaxYCm) * 0.5;
			const double Mz = Box.FloorZCm + 120.0;
			bool bMaskDry = false;
			double RoofCm = 0.0;
			const bool bOk = DryMask.SamplePoint(Mx, My, Mz, bMaskDry, RoofCm);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 Boat shed %s sheltered in Grid & DryMask"), *Box.Id),
			              Grid.IsPointSheltered(Mx, My, Mz) && bOk && bMaskDry);
			++D2BoatShedsSheltered;
		}
		if (Box.Id == TEXT("COV_CONN_D2_022"))
		{
			bAuditedConnD2022 = true;
			const FVector VerandaProbes[] = {
			    FVector(180.0, 8260.0, Box.FloorZCm + 120.0),
			    FVector(163.3, 8100.9, Box.FloorZCm + 120.0),
			    FVector(191.7, 8371.4, Box.FloorZCm + 120.0),
			};
			for (const FVector& P : VerandaProbes)
			{
				bool bMaskDry = false;
				double RoofCm = 0.0;
				const bool bOk = DryMask.SamplePoint(P.X, P.Y, P.Z, bMaskDry, RoofCm);
				Test.TestTrue(FString::Printf(TEXT("T-ENG-25 COV_CONN_D2_022 (8A) dry at (%.1f, %.1f)"), P.X, P.Y),
				              Grid.IsPointSheltered(P.X, P.Y, P.Z) && bOk && bMaskDry);
			}
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 D2 cover boxes == 116"), D2CoverCount, 116);
	Test.TestEqual(TEXT("T-ENG-25 Both D2 boat sheds OA_D2_01/02 audited"), D2BoatShedsSheltered, 2);
	Test.TestTrue(TEXT("T-ENG-25 COV_CONN_D2_022 (8A veranda dry mask) audited"), bAuditedConnD2022);
	AuditD2ConnectiveSheltersT25(Test, Grid);
	AuditD2LinkExposureT25(Test, Grid);
}

void AuditD5ConnectiveSheltersT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid)
{
	TArray<TSharedPtr<FJsonObject>> ConnRows;
	if (!LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test))
	{
		return;
	}
	int32 D5ShelteredCloisters = 0;
	int32 D5ExposedConnectives = 0;
	bool bVerifiedRelocatedWell = false;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString Id, Design;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("design"), Design);
		const TArray<TSharedPtr<FJsonValue>>* Ctr = nullptr;
		if (!Id.StartsWith(TEXT("CONN_D5_")) || !Row->TryGetArrayField(TEXT("centerCm"), Ctr) || !Ctr || Ctr->Num() < 3)
		{
			continue;
		}
		const double X = (*Ctr)[0]->AsNumber();
		const double Y = (*Ctr)[1]->AsNumber();
		const double Z = (*Ctr)[2]->AsNumber() + 120.0;
		if (Id == TEXT("CONN_D5_053"))
		{
			// DEC-144 reseated octagonal scholar well clear of LNK_D5_ScholarCourtClimb
			bVerifiedRelocatedWell =
			    FMath::IsNearlyEqual(X, 18525.0, 1.0) && FMath::IsNearlyEqual(Y, 1710.0, 1.0);
			continue;
		}
		if (Design.Contains(TEXT("MarketArcade")))
		{
			++D5ShelteredCloisters;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 D5 covered cloister %s sheltered"), *Id),
			              Grid.IsPointSheltered(X, Y, Z));
		}
		else
		{
			++D5ExposedConnectives;
			Test.TestFalse(FString::Printf(TEXT("T-ENG-25 D5 unroofed connective %s exposed"), *Id),
			               Grid.IsPointSheltered(X, Y, Z));
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 Audited both D5 covered cloister pavilions (079/083)"), D5ShelteredCloisters, 2);
	Test.TestEqual(TEXT("T-ENG-25 Audited all 22 D5 open-street unroofed connectives exposed"), D5ExposedConnectives, 22);
	Test.TestTrue(TEXT("T-ENG-25 Relocated CONN_D5_053 scholar well verified at [18525, 1710]"), bVerifiedRelocatedWell);
}

void AuditD5LinkExposureT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid)
{
	TArray<TSharedPtr<FJsonObject>> LinkRows;
	if (!LoadV3PartitionRows(TEXT("Links"), LinkRows, Test))
	{
		return;
	}
	int32 D5OpenLinks = 0;
	for (const TSharedPtr<FJsonObject>& Row : LinkRows)
	{
		FString Id, Kind;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("kind"), Kind);
		const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
		if (!Id.StartsWith(TEXT("LNK_D5_")) || (Kind != TEXT("alley") && Kind != TEXT("stair_street")) ||
		    !Row->TryGetArrayField(TEXT("pointsCm"), Pts) || !Pts || Pts->Num() < 2)
		{
			continue;
		}
		const int32 MidSeg = (Pts->Num() - 1) / 2;
		const TArray<TSharedPtr<FJsonValue>>* P0 = nullptr;
		const TArray<TSharedPtr<FJsonValue>>* P1 = nullptr;
		if (!(*Pts)[MidSeg]->TryGetArray(P0) || !(*Pts)[MidSeg + 1]->TryGetArray(P1) || !P0 || !P1 || P0->Num() < 3 ||
		    P1->Num() < 3)
		{
			continue;
		}
		const double Mx = 0.5 * ((*P0)[0]->AsNumber() + (*P1)[0]->AsNumber());
		const double My = 0.5 * ((*P0)[1]->AsNumber() + (*P1)[1]->AsNumber());
		const double Mz = 0.5 * ((*P0)[2]->AsNumber() + (*P1)[2]->AsNumber()) + 120.0;
		Test.TestFalse(FString::Printf(TEXT("T-ENG-25 D5 open link %s exposed"), *Id),
		               Grid.IsPointSheltered(Mx, My, Mz));
		++D5OpenLinks;
	}
	Test.TestEqual(TEXT("T-ENG-25 Audited all 11 D5 open ground links exposed"), D5OpenLinks, 11);
}

void AuditD5ShelterThresholdsT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid,
                                 const FMurimDryMaskSamplerT25& DryMask,
                                 const TArray<FMurimBuildingShelterSpec>& CoverBoxes)
{
	int32 D5CoverCount = 0;
	int32 D5CloistersSheltered = 0;
	for (const FMurimBuildingShelterSpec& Box : CoverBoxes)
	{
		if (Box.Id.Contains(TEXT("_D5_")))
		{
			++D5CoverCount;
		}
		if (Box.Id == TEXT("COV_CONN_D5_079") || Box.Id == TEXT("COV_CONN_D5_083"))
		{
			const double Mx = (Box.MinXCm + Box.MaxXCm) * 0.5;
			const double My = (Box.MinYCm + Box.MaxYCm) * 0.5;
			const double Mz = Box.FloorZCm + 120.0;
			bool bMaskDry = false;
			double RoofCm = 0.0;
			const bool bOk = DryMask.SamplePoint(Mx, My, Mz, bMaskDry, RoofCm);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 D5 cloister %s sheltered in Grid & DryMask"), *Box.Id),
			              Grid.IsPointSheltered(Mx, My, Mz) && bOk && bMaskDry);
			++D5CloistersSheltered;
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 D5 sheltered cover boxes == 114 (112 standing + 079/083)"), D5CoverCount, 114);
	Test.TestEqual(TEXT("T-ENG-25 Both D5 cloister cover boxes COV_CONN_D5_079/083 audited"), D5CloistersSheltered, 2);
	AuditD5ConnectiveSheltersT25(Test, Grid);
	AuditD5LinkExposureT25(Test, Grid);
}

void AuditD3ShelterThresholdsT25(FAutomationTestBase& Test, const FMurimShelterGrid& Grid,
                                 const FMurimDryMaskSamplerT25& DryMask,
                                 const TArray<FMurimBuildingShelterSpec>& CoverBoxes)
{
	int32 D3CoverCount = 0;
	int32 D3ArcadesSheltered = 0;
	bool bAuditedConnD3109 = false;
	for (const FMurimBuildingShelterSpec& Box : CoverBoxes)
	{
		if (Box.Id.Contains(TEXT("_D3_")) || Box.Id.Contains(TEXT("LM_CustomsHouse")) ||
		    Box.Id.Contains(TEXT("LM_PortGuildhall")))
		{
			++D3CoverCount;
		}
		if (Box.Id == TEXT("COV_CONN_D3_104") || Box.Id == TEXT("COV_CONN_D3_109"))
		{
			const double Mx = (Box.MinXCm + Box.MaxXCm) * 0.5;
			const double My = (Box.MinYCm + Box.MaxYCm) * 0.5;
			const double Mz = Box.FloorZCm + 120.0;
			bool bMaskDry = false;
			double RoofCm = 0.0;
			const bool bOk = DryMask.SamplePoint(Mx, My, Mz, bMaskDry, RoofCm);
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 D3 arcade %s sheltered in Grid & DryMask"), *Box.Id),
			              Grid.IsPointSheltered(Mx, My, Mz) && bOk && bMaskDry);
			++D3ArcadesSheltered;
			if (Box.Id == TEXT("COV_CONN_D3_109"))
			{
				bAuditedConnD3109 = true;
			}
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 D3 sheltered cover boxes == 73 (incl. COV_CONN_D3_104 & COV_CONN_D3_109)"),
	               D3CoverCount, 73);
	Test.TestEqual(TEXT("T-ENG-25 Both D3 covered arcades COV_CONN_D3_104/109 audited"), D3ArcadesSheltered, 2);
	Test.TestTrue(TEXT("T-ENG-25 COV_CONN_D3_109 receiving arcade audited"), bAuditedConnD3109);

	TArray<TSharedPtr<FJsonObject>> ConnRows;
	if (!LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test))
	{
		return;
	}
	int32 D3ShelteredArcades = 0;
	int32 D3ExposedConnectives = 0;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString Id, Design;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("design"), Design);
		const TArray<TSharedPtr<FJsonValue>>* Ctr = nullptr;
		if (!Id.StartsWith(TEXT("CONN_D3_")) || !Row->TryGetArrayField(TEXT("centerCm"), Ctr) || !Ctr || Ctr->Num() < 3)
		{
			continue;
		}
		const double X = (*Ctr)[0]->AsNumber();
		const double Y = (*Ctr)[1]->AsNumber();
		const double Z = (*Ctr)[2]->AsNumber() + 120.0;
		if (Design.Contains(TEXT("MarketArcade")))
		{
			++D3ShelteredArcades;
			Test.TestTrue(FString::Printf(TEXT("T-ENG-25 D3 covered arcade %s sheltered"), *Id),
			              Grid.IsPointSheltered(X, Y, Z));
		}
		else
		{
			++D3ExposedConnectives;
			Test.TestFalse(FString::Printf(TEXT("T-ENG-25 D3 unroofed connective %s exposed"), *Id),
			               Grid.IsPointSheltered(X, Y, Z));
		}
	}
	Test.TestEqual(TEXT("T-ENG-25 Audited both D3 covered arcades (104/109)"), D3ShelteredArcades, 2);
	Test.TestEqual(TEXT("T-ENG-25 Audited all 19 D3 unroofed connectives exposed"), D3ExposedConnectives, 19);
}
} // namespace

// T-ENG-25: Sheltered-interior 16-bit dry masking, CPD[3]/bIsInteriorDry, Signal Tower +44 m exposure & Niagara
// occlusion.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinDryMaskAndNiagaraAuditT25Test,
                                 "MurimGame.Integration.T_ENG_25_ShelteredDryMaskAndNiagaraOcclusion",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinDryMaskAndNiagaraAuditT25Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	TArray<FMurimBuildingShelterSpec> Buildings;
	FVector4f ShelterBounds = FVector4f::Zero();
	TestTrue(TEXT("T-ENG-25 Loaded ShuangjinBuildings.json"),
	         UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(Buildings, ShelterBounds));
	TestTrue(TEXT("T-ENG-25 v3 cover specs loaded == 511 (>= 463, <= 4096)"),
	         Buildings.Num() == MurimConfigLimits::ExpectedCoverBoxes &&
	             Buildings.Num() >= MurimConfigLimits::ExpectedStandingBuildings &&
	             Buildings.Num() <= MurimConfigLimits::MaxCoverBoxes);
	TestTrue(TEXT("T-ENG-25 Complete 4609-cell shelter grid activatable"), Refs.TW->CanActivateCityShelterGrid());
	TestEqual(TEXT("T-ENG-25 ShelterGrid prefix count == 4609"), Refs.TW->GetShelterCellOffsets().Num(),
	          MurimConfigLimits::ShelterGridPrefixCount);
	TestTrue(TEXT("T-ENG-25 ShelterGrid box indices non-empty"), Refs.TW->GetShelterBoxIndices().Num() > 0);

	// Independent exact O(N) CPU oracle parity vs FMurimShelterGrid (interior, boundary, above-roof, edge cells, open
	// deck)
	const FMurimShelterGrid& Grid = Refs.TW->GetShelterGrid();
	auto ExactOracleSheltered = [&Buildings](double XCm, double YCm, double ZCm) -> bool
	{
		for (const FMurimBuildingShelterSpec& B : Buildings)
		{
			if (XCm >= B.MinXCm && XCm <= B.MaxXCm && YCm >= B.MinYCm && YCm <= B.MaxYCm && ZCm >= B.FloorZCm &&
			    ZCm <= (B.RoofZCm - 20.0))
			{
				return true;
			}
		}
		return false;
	};
	for (int32 Idx = 0; Idx < FMath::Min(Buildings.Num(), 32); ++Idx)
	{
		const FMurimBuildingShelterSpec& B = Buildings[Idx];
		const double MidX = (B.MinXCm + B.MaxXCm) * 0.5;
		const double MidY = (B.MinYCm + B.MaxYCm) * 0.5;
		TestEqual(FString::Printf(TEXT("T-ENG-25 Grid==Oracle interior %s"), *B.Id),
		          Grid.IsPointSheltered(MidX, MidY, B.FloorZCm + 120.0),
		          ExactOracleSheltered(MidX, MidY, B.FloorZCm + 120.0));
		TestEqual(FString::Printf(TEXT("T-ENG-25 Grid==Oracle above-roof %s"), *B.Id),
		          Grid.IsPointSheltered(MidX, MidY, B.RoofZCm + 50.0),
		          ExactOracleSheltered(MidX, MidY, B.RoofZCm + 50.0));
		TestEqual(FString::Printf(TEXT("T-ENG-25 Grid==Oracle boundary %s"), *B.Id),
		          Grid.IsPointSheltered(B.MinXCm - 5.0, MidY, B.FloorZCm + 120.0),
		          ExactOracleSheltered(B.MinXCm - 5.0, MidY, B.FloorZCm + 120.0));
	}
	TestFalse(TEXT("T-ENG-25 Grid reports Signal Tower +44 m deck exposed"),
	          Grid.IsPointSheltered(-5760.0, 22160.0, 4450.0));
	TestFalse(TEXT("T-ENG-25 Grid reports domain outer edge exposed"),
	          Grid.IsPointSheltered(-26390.0, -28790.0, 200.0));

	FMurimDryMaskSamplerT25 DryMask;
	TestTrue(TEXT("T-ENG-25 Loaded uncompressed 2048x2048 city T_Shuangjin_Mask_InteriorDry"),
	         DryMask.Load(ShelterBounds));
	if (DryMask.LoadedTexture)
	{
		TestEqual(TEXT("T-ENG-25 City T_Shuangjin_Mask_InteriorDry Compression == VectorDisplacementmap"),
		          static_cast<uint8>(DryMask.LoadedTexture->CompressionSettings.GetValue()),
		          static_cast<uint8>(TC_VectorDisplacementmap));
		TestEqual(TEXT("T-ENG-25 City T_Shuangjin_Mask_InteriorDry Filter == Nearest"),
		          static_cast<uint8>(DryMask.LoadedTexture->Filter.GetValue()), static_cast<uint8>(TF_Nearest));
		TestFalse(TEXT("T-ENG-25 City T_Shuangjin_Mask_InteriorDry SRGB == false"),
		          static_cast<bool>(DryMask.LoadedTexture->SRGB));
		TestTrue(TEXT("T-ENG-25 City T_Shuangjin_Mask_InteriorDry NeverStream == true"),
		         static_cast<bool>(DryMask.LoadedTexture->NeverStream));
	}

#if WITH_EDITORONLY_DATA
	if (const UMaterialFunction* CityWeatherFn = LoadObject<UMaterialFunction>(
	        nullptr, TEXT("/Game/Environment/Shuangjin/Motion/MF_SJ_WeatherSurface.MF_SJ_WeatherSurface")))
	{
		bool bBoundCityDryMask = false;
		for (const TObjectPtr<UMaterialExpression>& Expr : CityWeatherFn->GetExpressions())
		{
			if (const UMaterialExpressionTextureSample* Ts = Cast<UMaterialExpressionTextureSample>(Expr.Get()))
			{
				if (Ts->Texture == DryMask.LoadedTexture && DryMask.LoadedTexture != nullptr)
				{
					bBoundCityDryMask = true;
					break;
				}
			}
		}
		TestTrue(
		    TEXT("T-ENG-25 MF_SJ_WeatherSurface binds city /Game/Materials/Shuangjin/T_Shuangjin_Mask_InteriorDry"),
		    bBoundCityDryMask);
	}
	else
	{
		AddError(TEXT("T-ENG-25 Failed to load /Game/Environment/Shuangjin/Motion/MF_SJ_WeatherSurface"));
	}
#endif

	int32 ShelterVolumesCount = 0;
	for (TActorIterator<AMurimInteriorShelterVolume> It(Refs.World); It; ++It)
	{
		++ShelterVolumesCount;
	}
	TestTrue(TEXT("T-ENG-25 AMurimInteriorShelterVolume count >= 440"), ShelterVolumesCount >= 440);
	TestEqual(TEXT("T-ENG-25 One shelter volume per cover spec"), ShelterVolumesCount, Buildings.Num());

	TArray<TSharedPtr<FJsonObject>> LotRowsT25;
	if (LoadV3PartitionRows(TEXT("Lots"), LotRowsT25, *this))
	{
		int32 AuditedOpenStorefronts = 0;
		for (const TSharedPtr<FJsonObject>& LotRow : LotRowsT25)
		{
			FString ApertureKind;
			LotRow->TryGetStringField(TEXT("apertureKind"), ApertureKind);
			if (ApertureKind != TEXT("OpenStorefront"))
			{
				continue;
			}
			const TArray<TSharedPtr<FJsonValue>>* CenterArr = nullptr;
			if (LotRow->TryGetArrayField(TEXT("centerCm"), CenterArr) && CenterArr && CenterArr->Num() >= 3)
			{
				const double X = (*CenterArr)[0]->AsNumber();
				const double Y = (*CenterArr)[1]->AsNumber();
				const double Z = (*CenterArr)[2]->AsNumber() + 120.0;
				++AuditedOpenStorefronts;
				FString LotId;
				LotRow->TryGetStringField(TEXT("id"), LotId);
				TestTrue(FString::Printf(TEXT("T-ENG-25 OpenStorefront %s ground space sheltered"), *LotId),
				         Grid.IsPointSheltered(X, Y, Z));
			}
		}
		TestEqual(TEXT("T-ENG-25 Verified all 186 OpenStorefront ground spaces sheltered"), AuditedOpenStorefronts,
		          MurimConfigLimits::ExpectedOpenStorefronts);
	}

	AuditD2ShelterThresholdsT25(*this, Grid, DryMask, Buildings);
	AuditD3ShelterThresholdsT25(*this, Grid, DryMask, Buildings);
	AuditD5ShelterThresholdsT25(*this, Grid, DryMask, Buildings);

	for (const FMurimBuildingShelterSpec& Bld : Buildings)
	{
		const double ProbeX = (Bld.MinXCm + Bld.MaxXCm) * 0.5;
		const double ProbeY = (Bld.MinYCm + Bld.MaxYCm) * 0.5;
		const double ProbeZ = Bld.FloorZCm + 120.0;
		bool bSheltered = false;
		double DecodedRoofCm = 0.0;
		double TexelCenterX = ProbeX;
		double TexelCenterY = ProbeY;
		const bool bSampleOk =
		    DryMask.SamplePoint(ProbeX, ProbeY, ProbeZ, bSheltered, DecodedRoofCm, &TexelCenterX, &TexelCenterY);
		// The 2D top-down 16-bit dry mask rasterizes the maximum roof elevation at each Nearest texel center.
		double ExpectedMaxRoofCm = Bld.RoofZCm;
		double ExpectedTexelRoofCm = Bld.RoofZCm;
		for (const FMurimBuildingShelterSpec& Other : Buildings)
		{
			if (ProbeX >= Other.MinXCm && ProbeX <= Other.MaxXCm && ProbeY >= Other.MinYCm && ProbeY <= Other.MaxYCm &&
			    Other.RoofZCm > ExpectedMaxRoofCm)
			{
				ExpectedMaxRoofCm = Other.RoofZCm;
			}
			if (TexelCenterX >= Other.MinXCm && TexelCenterX <= Other.MaxXCm && TexelCenterY >= Other.MinYCm &&
			    TexelCenterY <= Other.MaxYCm && Other.RoofZCm > ExpectedTexelRoofCm)
			{
				ExpectedTexelRoofCm = Other.RoofZCm;
			}
		}
		TestTrue(FString::Printf(TEXT("T-ENG-25 Dry mask probe %s reports ShelterMask == 1.0 (roof=%.1f)"), *Bld.Id,
		                         DecodedRoofCm),
		         bSampleOk && bSheltered);
		const bool bRoofMatches = FMath::IsNearlyEqual(DecodedRoofCm, ExpectedMaxRoofCm, 1.0) ||
		                          FMath::IsNearlyEqual(DecodedRoofCm, ExpectedTexelRoofCm, 1.0);
		TestTrue(
		    FString::Printf(
		        TEXT("T-ENG-25 Dry mask %s 16-bit roof elevation within 1 cm of column max RoofZCm (%.1f vs %.1f)"),
		        *Bld.Id, DecodedRoofCm, ExpectedTexelRoofCm),
		    bRoofMatches);
	}

	// Open +44 m Signal Tower lookout deck sits above the 42 m shrine/tower roof threshold -> ShelterMask == 0.0
	bool bDeckSheltered = true;
	double DeckRoofCm = 0.0;
	const bool bDeckOk = DryMask.SamplePoint(-5760.0, 22160.0, 4450.0, bDeckSheltered, DeckRoofCm);
	TestTrue(TEXT("T-ENG-25 Signal Tower +44 m lookout deck above roof -> ShelterMask == 0.0"),
	         bDeckOk && !bDeckSheltered);

	// Audit MI_Arch_TimberWeathered vs MI_Arch_TimberWeathered_Interior bIsInteriorDry parameter
	UMaterialInterface* ExtTimber = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Shuangjin/Architecture/MI_Arch_TimberWeathered.MI_Arch_TimberWeathered"));
	UMaterialInterface* IntTimber = LoadObject<UMaterialInterface>(
	    nullptr, TEXT("/Game/Environment/Shuangjin/Architecture/"
		              "MI_Arch_TimberWeathered_Interior.MI_Arch_TimberWeathered_Interior"));
	TestNotNull(TEXT("T-ENG-25 Loaded MI_Arch_TimberWeathered"), ExtTimber);
	TestNotNull(TEXT("T-ENG-25 Loaded MI_Arch_TimberWeathered_Interior"), IntTimber);
	if (ExtTimber && IntTimber)
	{
		float ExtDry = -1.0f;
		float IntDry = -1.0f;
		ExtTimber->GetScalarParameterValue(FName(TEXT("bIsInteriorDry")), ExtDry);
		IntTimber->GetScalarParameterValue(FName(TEXT("bIsInteriorDry")), IntDry);
		TestTrue(TEXT("T-ENG-25 MI_Arch_TimberWeathered bIsInteriorDry == 0.0"),
		         FMath::IsNearlyEqual(ExtDry, 0.0f, 1e-4f));
		TestTrue(TEXT("T-ENG-25 MI_Arch_TimberWeathered_Interior bIsInteriorDry == 1.0"),
		         FMath::IsNearlyEqual(IntDry, 1.0f, 1e-4f));
	}

	// Verify CPD[3] == 1.0 on sheltered Landmark _Int & SM_Int_* actors/instances vs 0.0 on exposed deck, explicit
	// outdoor D6 interior-mesh placements & _Ext
	struct FExposedInteriorPlacementSpec
	{
		const TCHAR* Id;
		const TCHAR* MeshName;
		FVector LocationCm;
		int32 MatchCount;
		int32 DryInstanceCount;
	};
	static constexpr double ExposedPlacementToleranceCm = 1.0;
	FExposedInteriorPlacementSpec ExposedInteriorPlacements[] = {
	    {TEXT("PlumTea_Stool"), TEXT("SM_Int_Furniture_08"), FVector(21038.445953, 17770.58731, 2619.0), 0, 0},
	    {TEXT("WestWax_Candle"), TEXT("SM_Int_Decor_45"), FVector(-12466.798122, 25292.660774, 1722.34), 0, 0},
	};
	int32 IntCpdVerified = 0;
	int32 ExtCpdVerified = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		TArray<UStaticMeshComponent*> Comps;
		Actor->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (!Mesh)
			{
				continue;
			}
			const FString Name = Mesh->GetName();
			if (Name.EndsWith(TEXT("_Int")) || Name.StartsWith(TEXT("SM_Int_")))
			{
				const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp);
				const TArray<float>& Cpd = Comp->GetDefaultCustomPrimitiveData().Data;
				// CPD is shared by the entire component. Verify each instance against its own placement.
				const int32 InstanceCount = Ism ? Ism->GetInstanceCount() : 1;
				bool bHasDryInstance = false;
				for (int32 Index = 0; Index < InstanceCount; ++Index)
				{
					FVector Loc = Comp->GetComponentLocation();
					if (Ism)
					{
						FTransform InstXf;
						if (!Ism->GetInstanceTransform(Index, InstXf, true))
						{
							AddError(FString::Printf(TEXT("T-ENG-25 Missing transform for %s instance %d"), *Name, Index));
							continue;
						}
						Loc = InstXf.GetLocation();
					}

					bool bExposed = Name == TEXT("SM_Landmark_SignalTower_Int") ||
					                (Loc.Z >= 4350.0 && !ExactOracleSheltered(Loc.X, Loc.Y, Loc.Z + 10.0));
					for (FExposedInteriorPlacementSpec& Spec : ExposedInteriorPlacements)
					{
						if (Name != Spec.MeshName)
						{
							continue;
						}
						if (FVector::Dist(Loc, Spec.LocationCm) <= ExposedPlacementToleranceCm)
						{
							++Spec.MatchCount;
							bExposed = true;
							TestTrue(FString::Printf(TEXT("T-ENG-25 %s outside cover"), Spec.Id),
							         !ExactOracleSheltered(Loc.X, Loc.Y, Loc.Z) &&
							             !ExactOracleSheltered(Loc.X, Loc.Y, Loc.Z + 10.0) &&
							             !Grid.IsPointSheltered(Loc.X, Loc.Y, Loc.Z + 10.0));
						}
						else if (!bExposed)
						{
							++Spec.DryInstanceCount;
						}
					}
					const float ExpectedDry = bExposed ? 0.0f : 1.0f;
					TestTrue(FString::Printf(TEXT("T-ENG-25 %s instance %d at %.1f,%.1f,%.1f CPD[3] == %.1f"),
					                         *Name, Index, Loc.X, Loc.Y, Loc.Z, ExpectedDry),
					         Cpd.Num() >= 4 && FMath::IsNearlyEqual(Cpd[3], ExpectedDry, 1e-4f));
					bHasDryInstance |= !bExposed;
				}
				if (bHasDryInstance)
				{
					++IntCpdVerified;
				}
			}
			else if (Name.EndsWith(TEXT("_Ext")))
			{
				const TArray<float>& Cpd = Comp->GetDefaultCustomPrimitiveData().Data;
				TestTrue(FString::Printf(TEXT("T-ENG-25 %s CPD[3] == 0.0"), *Name),
				         Cpd.Num() >= 4 && FMath::IsNearlyEqual(Cpd[3], 0.0f, 1e-4f));
				++ExtCpdVerified;
			}
		}
	}
	for (const FExposedInteriorPlacementSpec& Spec : ExposedInteriorPlacements)
	{
		TestEqual(FString::Printf(TEXT("T-ENG-25 Exposed %s (%s) found exactly once"), Spec.Id, Spec.MeshName),
		          Spec.MatchCount, 1);
		TestTrue(FString::Printf(TEXT("T-ENG-25 Interior %s dry instances verified (got %d)"), Spec.MeshName,
		                         Spec.DryInstanceCount),
		         Spec.DryInstanceCount > 0);
	}
	TestTrue(TEXT("T-ENG-25 Verified CPD[3] == 1.0 across interior meshes"), IntCpdVerified >= 15);
	TestTrue(TEXT("T-ENG-25 Verified CPD[3] == 0.0 across exterior landmark meshes"), ExtCpdVerified >= 8);

	// Verify runtime ShelterFogScale + Niagara User.ShelterRoofBoxes (90 Float4 entries) under Rain/Snow
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	Refs.TW->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
	Refs.TW->ForceWeather(EMurimWeatherState::Snow, true);
	Refs.GhostCamera->SetCameraPoseForPlaytest(10800.0, -2800.0, 950.0, 180.0, 0.0); // Inside Grand Teahouse
	Refs.TW->Tick(0.05f);
	TestTrue(TEXT("T-ENG-25 Interior Grand Teahouse FogSuppression == 1.0 -> ShelterFogScale == 0.25"),
	         FMath::IsNearlyEqual(AMurimInteriorShelterVolume::EvaluateFogSuppressionAtLocation(
	                                  Refs.World, FVector(10800.0, -2800.0, 950.0)),
	                              1.0f, 1e-3f));

	const FName OutdoorTags[8] = {MurimSceneTags::ValleyMistVfx,    MurimSceneTags::RainVfx,
	                              MurimSceneTags::SnowVfx,          MurimSceneTags::AutumnLeavesVfx,
	                              MurimSceneTags::BlossomPetalsVfx, MurimSceneTags::SunlitMotesVfx,
	                              MurimSceneTags::FirefliesVfx,     MurimSceneTags::WindGustVfx};
	for (const FName Tag : OutdoorTags)
	{
		UNiagaraComponent* Comp = Refs.TW->GetBoundVfxComponent(Tag);
		TestNotNull(FString::Printf(TEXT("T-ENG-25 Outdoor Niagara [%s] valid"), *Tag.ToString()), Comp);
		const UNiagaraDataInterfaceArrayFloat4* Di = ReadShelterBoxesDiT25(Comp);
		TestNotNull(FString::Printf(TEXT("T-ENG-25 %s binds User.ShelterRoofBoxes"), *Tag.ToString()), Di);
		const TArray<FVector4> LiveBoxes = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector4(
		    Comp, MurimNiagaraParams::ShelterRoofBoxes);
		const TArray<int32> LiveCells =
		    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterCells);
		const TArray<int32> LiveIndices =
		    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterIndices);
		TestEqual(FString::Printf(TEXT("T-ENG-25 %s User.ShelterRoofBoxes == 2*CoverCount (reject old 90 truncation)"),
		                          *Tag.ToString()),
		          LiveBoxes.Num(), Buildings.Num() * 2);
		TestEqual(FString::Printf(TEXT("T-ENG-25 %s User.ShelterCells == 4609"), *Tag.ToString()), LiveCells.Num(),
		          MurimConfigLimits::ShelterGridPrefixCount);
		TestTrue(FString::Printf(TEXT("T-ENG-25 %s User.ShelterIndices non-empty"), *Tag.ToString()),
		         LiveIndices.Num() > 0);
	}

	return !HasAnyErrors();
}

// T-ENG-26: Seamless 6-district partition tiling 274,400 m^2, compass updates & perimeter/water/sky clamps.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinDistrictsAndBoundsAuditT26Test,
                                 "MurimGame.Integration.T_ENG_26_SixDistrictPartitionAndBoundsClamp",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinDistrictsAndBoundsAuditT26Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	FMurimDistrictsConfig DistrictsCfg;
	FMurimShuangjinBoundsConfig BoundsCfg;
	TestTrue(TEXT("T-ENG-26 Loaded ShuangjinDistricts.json"),
	         UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(DistrictsCfg));
	TestTrue(TEXT("T-ENG-26 Loaded ShuangjinBounds.json"),
	         UMurimConfigFileLoader::LoadShuangjinBoundsConfig(BoundsCfg));
	TestEqual(TEXT("T-ENG-26 Exactly 6 districts configured"), DistrictsCfg.Districts.Num(), 6);

	const double AreaSqM = ((BoundsCfg.PlayableMaxXCm - BoundsCfg.PlayableMinXCm) / 100.0) *
	                       ((BoundsCfg.PlayableMaxYCm - BoundsCfg.PlayableMinYCm) / 100.0);
	TestTrue(FString::Printf(TEXT("T-ENG-26 Playable area == 274400 m^2 (got %.1f)"), AreaSqM),
	         FMath::IsNearlyEqual(AreaSqM, 274400.0, 1.0));

	// Verify exact gapless tiling across the 490 m x 560 m rectangle (20 m step grid)
	FMurimDistrictModel DistrictModel;
	DistrictModel.Configure(DistrictsCfg);
	TSet<uint8> SeenDistricts;
	for (double X = BoundsCfg.PlayableMinXCm + 100.0; X <= BoundsCfg.PlayableMaxXCm - 100.0; X += 2000.0)
	{
		for (double Y = BoundsCfg.PlayableMinYCm + 100.0; Y <= BoundsCfg.PlayableMaxYCm - 100.0; Y += 2000.0)
		{
			const EMurimDistrictId D = DistrictModel.ResolveDistrictStateless(X, Y);
			SeenDistricts.Add(static_cast<uint8>(D));
			int32 OverlapCount = 0;
			for (const FMurimDistrictRect& Spec : DistrictsCfg.Districts)
			{
				if (X >= Spec.MinXCm && X < Spec.MaxXCm && Y >= Spec.MinYCm && Y < Spec.MaxYCm)
				{
					++OverlapCount;
				}
			}
			TestEqual(FString::Printf(TEXT("T-ENG-26 Point (%.0f, %.0f) covered by exactly 1 district"), X, Y),
			          OverlapCount, 1);
		}
	}
	TestEqual(TEXT("T-ENG-26 All 6 districts visited on grid"), SeenDistricts.Num(), 6);

	// Enter LiveCity and verify CompassWidget quiet district label updates across all 6 centroids + silent bounds clamp
	Refs.UI->GetTitleScreenWidget()->ClickStart();
	UMurimCompassWidget* Compass = Refs.UI->GetCompassWidget();
	TestNotNull(TEXT("T-ENG-26 CompassWidget valid"), Compass);
	for (const FMurimDistrictRect& Spec : DistrictsCfg.Districts)
	{
		Refs.GhostCamera->SetCameraPoseForPlaytest(Spec.CentroidXCm, Spec.CentroidYCm, 3000.0, -90.0, 0.0);
		Refs.TW->Tick(0.05f);
		if (Compass)
		{
			TestEqual(FString::Printf(TEXT("T-ENG-26 Compass displays %s"), *Spec.DisplayName),
			          Refs.TW->GetCurrentDistrictDisplayName(), Spec.DisplayName);
		}
	}

	// Test silent horizontal, water-floor, and sky-ceiling clamps
	struct FClampProbe
	{
		FVector Input;
		FVector ExpectedClampMin;
		FVector ExpectedClampMax;
		const TCHAR* Label;
	};
	const FClampProbe Probes[] = {
	    {FVector(-30000.0, -35000.0, 50.0), FVector(-25500.0, -28000.0, 95.0), FVector(-25490.0, -27990.0, 200.0),
	     TEXT("West/South/WaterFloor")},
	    {FVector(28000.0, 32000.0, 18000.0), FVector(23490.0, 27990.0, 15990.0), FVector(23500.0, 28000.0, 16000.0),
	     TEXT("East/North/SkyCeiling")},
	    {FVector(26000.0, -30500.0, 2600.0), FVector(23490.0, -28000.0, 2590.0), FVector(23500.0, -27990.0, 2610.0),
	     TEXT("D5NorthEastCrest")},
	    {FVector(26000.0, 14850.0, 2800.0), FVector(23490.0, 14840.0, 2790.0), FVector(23500.0, 14860.0, 2810.0),
	     TEXT("D5SouthEastCrest")}};
	for (const FClampProbe& P : Probes)
	{
		Refs.GhostCamera->SetCameraPoseForPlaytest(P.Input.X, P.Input.Y, P.Input.Z, 0.0, 0.0);
		const FMurimVec3 Out = Refs.GhostCamera->GetPose().PositionCm;
		TestTrue(FString::Printf(TEXT("T-ENG-26 Clamp %s -> (%.1f, %.1f, %.1f)"), P.Label, Out.X, Out.Y, Out.Z),
		         Out.X >= P.ExpectedClampMin.X - 1.0 && Out.X <= P.ExpectedClampMax.X + 1.0 &&
		             Out.Y >= P.ExpectedClampMin.Y - 1.0 && Out.Y <= P.ExpectedClampMax.Y + 1.0 &&
		             Out.Z >= P.ExpectedClampMin.Z - 1.0 && Out.Z <= P.ExpectedClampMax.Z + 1.0);
	}

	// Verify v0.2.2 street, alley/stair_street, hub, and air links across D1-D6 stay within playable bounds + all v3
	// manifests
	TArray<TSharedPtr<FJsonObject>> LinkRows;
	// Consume each return once, first for the six districts and then for the standing lots.
	TMap<FString, FString> AirTargets;
	if (LoadV3PartitionRows(TEXT("Links"), LinkRows, *this))
	{
		int32 StreetCount = 0;
		int32 AlleyAndStairCount = 0;
		int32 HubCount = 0;
		int32 AirCount = 0;
		for (const TSharedPtr<FJsonObject>& LinkObj : LinkRows)
		{
			FString Kind;
			LinkObj->TryGetStringField(TEXT("kind"), Kind);
			if (Kind == TEXT("street"))
			{
				++StreetCount;
			}
			else if (Kind == TEXT("alley") || Kind == TEXT("stair_street"))
			{
				++AlleyAndStairCount;
			}
			else if (Kind == TEXT("hub"))
			{
				++HubCount;
			}
			else if (Kind == TEXT("air"))
			{
				++AirCount;
				FString OwnerId;
				FString FromNode;
				FString ToNode;
				LinkObj->TryGetStringField(TEXT("ownerId"), OwnerId);
				LinkObj->TryGetStringField(TEXT("from"), FromNode);
				LinkObj->TryGetStringField(TEXT("to"), ToNode);
				TestFalse(TEXT("T-ENG-26 Air link owner is required"), OwnerId.IsEmpty());
				TestFalse(FString::Printf(TEXT("T-ENG-26 Duplicate air link for %s"), *OwnerId),
				          AirTargets.Contains(OwnerId));
				AirTargets.Add(OwnerId, ToNode);
				if (ToNode == TEXT("AIR_Home_Pose"))
				{
					TestEqual(FString::Printf(TEXT("T-ENG-26 Home route origin for %s"), *OwnerId), FromNode,
					          FString::Printf(TEXT("AIR_%s_Overhead"), *OwnerId));
				}
			}

			const TArray<TSharedPtr<FJsonValue>>* PtsArr = nullptr;
			if (LinkObj->TryGetArrayField(TEXT("pointsCm"), PtsArr) && PtsArr)
			{
				for (const TSharedPtr<FJsonValue>& PtVal : *PtsArr)
				{
					const TArray<TSharedPtr<FJsonValue>>* Coords = nullptr;
					if (PtVal.IsValid() && PtVal->TryGetArray(Coords) && Coords && Coords->Num() >= 2)
					{
						const double PX = (*Coords)[0]->AsNumber();
						const double PY = (*Coords)[1]->AsNumber();
						TestTrue(TEXT("T-ENG-26 Link point within playable bounds"),
						         PX >= BoundsCfg.PlayableMinXCm - 500.0 && PX <= BoundsCfg.PlayableMaxXCm + 500.0 &&
						             PY >= BoundsCfg.PlayableMinYCm - 500.0 && PY <= BoundsCfg.PlayableMaxYCm + 500.0);
					}
				}
			}
		}
		TestTrue(TEXT("T-ENG-26 Public street links >= 12"), StreetCount >= 12);
		TestTrue(TEXT("T-ENG-26 Alley + stair_street links >= 10"), AlleyAndStairCount >= 10);
		TestEqual(TEXT("T-ENG-26 Hub squares == 16"), HubCount, 16);
		constexpr int32 DistrictCount = 6;
		TestEqual(TEXT("T-ENG-26 Indexed air links == 465"), AirCount,
		          MurimConfigLimits::ExpectedStandingBuildings + DistrictCount);
		for (int32 District = 1; District <= DistrictCount; ++District)
		{
			const FString Owner = FString::Printf(TEXT("D%d"), District);
			FString Target;
			AirTargets.RemoveAndCopyValue(Owner, Target);
			TestEqual(FString::Printf(TEXT("T-ENG-26 Home route for %s"), *Owner), Target,
			          FString(TEXT("AIR_Home_Pose")));
		}
		TestTrue(TEXT("T-ENG-26 Air return links >= 440"), AirTargets.Num() >= 440);
		TestEqual(TEXT("T-ENG-26 Building air returns == 463"), AirTargets.Num(),
		          MurimConfigLimits::ExpectedStandingBuildings);
	}

	TArray<TSharedPtr<FJsonObject>> LotRowsT26, ConnRowsT26, StallRowsT26, SceneRowsT26;
	TArray<FMurimDoorInstanceSpec> DoorSpecsT26;
	TestTrue(TEXT("T-ENG-26 ShuangjinDoors == 441"),
	         UMurimConfigFileLoader::LoadShuangjinDoorsConfig(DoorSpecsT26) &&
	             DoorSpecsT26.Num() == MurimConfigLimits::ExpectedWorkingDoors);
	if (LoadV3PartitionRows(TEXT("Lots"), LotRowsT26, *this))
	{
		int32 StandingT26 = 0;
		int32 OpenStorefrontsT26 = 0;
		for (const TSharedPtr<FJsonObject>& Row : LotRowsT26)
		{
			FString Id, Kind, ApertureKind;
			Row->TryGetStringField(TEXT("id"), Id);
			Row->TryGetStringField(TEXT("kind"), Kind);
			Row->TryGetStringField(TEXT("apertureKind"), ApertureKind);
			if (Kind == TEXT("Modular") || Kind == TEXT("Landmark"))
			{
				++StandingT26;
				FString DistrictId, Target;
				Row->TryGetStringField(TEXT("districtId"), DistrictId);
				AirTargets.RemoveAndCopyValue(Id, Target);
				TestEqual(FString::Printf(TEXT("T-ENG-26 Air return for %s"), *Id), Target,
				          FString::Printf(TEXT("AIR_D%d_Overhead"), ParseDistrictIndexOneBased(DistrictId)));
				if (ApertureKind == TEXT("OpenStorefront"))
				{
					++OpenStorefrontsT26;
				}
			}
		}
		TestEqual(TEXT("T-ENG-26 Standing lots == 463"), StandingT26, MurimConfigLimits::ExpectedStandingBuildings);
		TestEqual(TEXT("T-ENG-26 Open storefronts == 186"), OpenStorefrontsT26,
		          MurimConfigLimits::ExpectedOpenStorefronts);
		TestEqual(TEXT("T-ENG-26 No unclaimed air returns"), AirTargets.Num(), 0);
	}
	TestTrue(TEXT("T-ENG-26 Connectives == 131"),
	         LoadV3PartitionRows(TEXT("Connectives"), ConnRowsT26, *this) &&
	             ConnRowsT26.Num() == MurimConfigLimits::ExpectedConnectives);
	TestTrue(TEXT("T-ENG-26 Stalls == 290"),
	         LoadV3PartitionRows(TEXT("Stalls"), StallRowsT26, *this) &&
	             StallRowsT26.Num() == MurimConfigLimits::ExpectedStalls);
	TestTrue(TEXT("T-ENG-26 Scenes == 250"),
	         LoadV3PartitionRows(TEXT("Scenes"), SceneRowsT26, *this) &&
	             SceneRowsT26.Num() == MurimConfigLimits::ExpectedScenes);

	return !HasAnyErrors();
}

// T-ENG-27: Urban dusk/night lighting curves, Dawn fade-out, <= 32 shadow-light cap, emissive assets & pause freeze.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinUrbanLightingAuditT27Test,
                                 "MurimGame.Integration.T_ENG_27_UrbanNightLightingAndShadowCap",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinUrbanLightingAuditT27Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}

	Refs.UI->GetTitleScreenWidget()->ClickStart();
	Refs.TW->ForceWeather(EMurimWeatherState::Clear, true);

	auto AuditShadowAndVisibilityAtTick =
	    [this, &Refs](int32 TickInDay, float ExpectedWeight, bool bExpectLightsVisible, const TCHAR* Label)
	{
		Refs.TW->ForceClockState(1, EMurimSeason::Spring, 1, TickInDay);
		Refs.TW->Tick(0.05f);
		const float ActualWeight = Refs.TW->GetMpcParameterSnapshot().UrbanLightWeight;
		TestTrue(FString::Printf(TEXT("T-ENG-27 %s UrbanLightWeight == %.2f (got %.3f)"), Label, ExpectedWeight,
		                         ActualWeight),
		         FMath::IsNearlyEqual(ActualWeight, ExpectedWeight, 0.03f));

		int32 UrbanLightsTotal = 0;
		int32 VisibleUrbanLights = 0;
		int32 ShadowCastingUrbanLights = 0;
		for (TActorIterator<APointLight> It(Refs.World); It; ++It)
		{
			const APointLight* Pt = *It;
			if (!Pt || !Pt->ActorHasTag(MurimSceneTags::UrbanLight))
			{
				continue;
			}
			++UrbanLightsTotal;
			const ULightComponent* Lc = Pt->GetLightComponent();
			if (Lc && Lc->IsVisible())
			{
				++VisibleUrbanLights;
				if (Lc->CastShadows)
				{
					++ShadowCastingUrbanLights;
				}
			}
		}
		TestTrue(FString::Printf(TEXT("T-ENG-27 %s urban lights total <= 140 (got %d)"), Label, UrbanLightsTotal),
		         UrbanLightsTotal <= 140);
		TestTrue(TEXT("T-ENG-27 MurimUrbanLight actors present in L_Shuangjin"), UrbanLightsTotal > 10);
		if (bExpectLightsVisible)
		{
			TestTrue(FString::Printf(TEXT("T-ENG-27 %s active MurimUrbanLight > 0"), Label), VisibleUrbanLights > 0);
		}
		else
		{
			TestEqual(FString::Printf(TEXT("T-ENG-27 %s active MurimUrbanLight == 0"), Label), VisibleUrbanLights, 0);
		}
		TestTrue(FString::Printf(TEXT("T-ENG-27 %s shadow-casting urban lights <= 32 (got %d)"), Label,
		                         ShadowCastingUrbanLights),
		         ShadowCastingUrbanLights <= MurimConfigLimits::MaxShadowCastingUrbanLights);
	};

	AuditShadowAndVisibilityAtTick(21600, 0.00f, false, TEXT("12:00 Day"));
	AuditShadowAndVisibilityAtTick(32370, 0.00f, false, TEXT("17:59 LateDay"));
	AuditShadowAndVisibilityAtTick(33300, 0.50f, true, TEXT("18:30 DuskRamp"));
	AuditShadowAndVisibilityAtTick(34200, 1.00f, true, TEXT("19:00 FullDusk"));
	AuditShadowAndVisibilityAtTick(41400, 1.00f, true, TEXT("23:00 Night"));

	// Night 23:00 moon-tint, SkyLight floor, and EV exposure check
	{
		bool bFoundPpv = false;
		for (TActorIterator<APostProcessVolume> It(Refs.World); It; ++It)
		{
			if (const APostProcessVolume* Ppv = *It)
			{
				bFoundPpv = true;
				TestTrue(TEXT("T-ENG-27 23:00 Night AutoExposureMinBrightness >= 0.30"),
				         Ppv->Settings.AutoExposureMinBrightness >= 0.30f - 1e-3f);
				TestTrue(TEXT("T-ENG-27 23:00 Night AutoExposureBias < 0.0"), Ppv->Settings.AutoExposureBias < 0.0f);
			}
		}
		TestTrue(TEXT("T-ENG-27 APostProcessVolume present for Night exposure check"), bFoundPpv);

		bool bFoundMoon = false;
		for (TActorIterator<ADirectionalLight> It(Refs.World); It; ++It)
		{
			const ADirectionalLight* DL = *It;
			if (DL && DL->ActorHasTag(MurimSceneTags::MoonLight))
			{
				bFoundMoon = true;
				const ULightComponent* Lc = DL->GetLightComponent();
				const FLinearColor Col = Lc ? Lc->GetLightColor() : FLinearColor::Black;
				TestTrue(TEXT("T-ENG-27 23:00 Night MoonLight Intensity > 0"), Lc && Lc->Intensity > 0.0f);
				TestTrue(TEXT("T-ENG-27 23:00 Night MoonLight cool-blue tint (B > R)"), Col.B > Col.R);
			}
		}
		TestTrue(TEXT("T-ENG-27 MoonLight directional light present"), bFoundMoon);

		bool bFoundSky = false;
		for (TActorIterator<ASkyLight> It(Refs.World); It; ++It)
		{
			if (const USkyLightComponent* SkyComp = It->GetLightComponent())
			{
				bFoundSky = true;
				TestTrue(TEXT("T-ENG-27 23:00 Night SkyLight Intensity <= 0.08"), SkyComp->Intensity <= 0.08f + 1e-4f);
			}
		}
		TestTrue(TEXT("T-ENG-27 SkyLight present"), bFoundSky);
	}

	AuditShadowAndVisibilityAtTick(10800, 0.50f, true, TEXT("06:00 DawnFade"));

	// Verify 4 SM_Light_LanternGarland_01..04 meshes load cleanly
	for (int32 G = 1; G <= 4; ++G)
	{
		const FString GarlandPath = FString::Printf(
		    TEXT("/Game/Environment/Shuangjin/Lighting/SM_Light_LanternGarland_%02d.SM_Light_LanternGarland_%02d"), G,
		    G);
		TestNotNull(FString::Printf(TEXT("T-ENG-27 Loaded %s"), *GarlandPath),
		            LoadObject<UStaticMesh>(nullptr, *GarlandPath));
	}

	// Verify contracted emissive/glow assets and flame Niagara pause freeze at Dusk
	TestNotNull(
	    TEXT("T-ENG-27 Loaded M_MurimLanternEmissive"),
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimLanternEmissive.M_MurimLanternEmissive")));
	TestNotNull(TEXT("T-ENG-27 Loaded M_MurimWindowGlow"),
	            LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Core/M_MurimWindowGlow.M_MurimWindowGlow")));
	TestNotNull(TEXT("T-ENG-27 Loaded MI_Light_LanternFixtures_Emissive"),
	            LoadObject<UMaterialInterface>(
	                nullptr, TEXT("/Game/Environment/Shuangjin/Lighting/"
					              "MI_Light_LanternFixtures_Emissive.MI_Light_LanternFixtures_Emissive")));

	Refs.TW->ForceClockState(1, EMurimSeason::Spring, 1, 34200);
	Refs.TW->SetPaused(true);
	Refs.TW->Tick(0.05f);
	const float WindBeforePause = Refs.TW->GetMpcParameterSnapshot().WindTime;
	const float WeightBeforePause = Refs.TW->GetMpcParameterSnapshot().UrbanLightWeight;
	for (int32 Step = 0; Step < 20; ++Step)
	{
		Refs.TW->Tick(0.05f);
	}
	TestTrue(TEXT("T-ENG-27 Paused WindTime frozen (lantern flicker freeze)"),
	         FMath::IsNearlyEqual(Refs.TW->GetMpcParameterSnapshot().WindTime, WindBeforePause, 1e-6f));
	TestTrue(TEXT("T-ENG-27 Paused UrbanLightWeight frozen"),
	         FMath::IsNearlyEqual(Refs.TW->GetMpcParameterSnapshot().UrbanLightWeight, WeightBeforePause, 1e-6f));

	// Verify Low-tier interior fill cap (<= 24) and interior confinement
	int32 LowFillCount = 0;
	for (TActorIterator<APointLight> It(Refs.World); It; ++It)
	{
		const APointLight* Pt = *It;
		if (!Pt || !Pt->ActorHasTag(MurimSceneTags::LowTierInteriorFill))
		{
			continue;
		}
		++LowFillCount;
		const FVector Loc = Pt->GetActorLocation();
		TestTrue(FString::Printf(TEXT("T-ENG-27 LowTierInteriorFill %s confined to interior cover"), *Pt->GetName()),
		         Refs.TW->GetShelterGrid().IsPointSheltered(Loc.X, Loc.Y, Loc.Z));
	}
	TestTrue(FString::Printf(TEXT("T-ENG-27 LowTierInteriorFill count <= 24 (got %d)"), LowFillCount),
	         LowFillCount <= MurimConfigLimits::MaxLowTierInteriorFillLights);

	Refs.TW->SetPaused(false);
	return !HasAnyErrors();
}

namespace
{
void AuditSingleBerthExtremaT28(FAutomationTestBase& Test, AMurimBerthActor* Berth, const FMurimMotionModel& Motion)
{
	if (!Berth || !Berth->GetHullMeshComponent() || !Berth->GetStationaryEnvelopeCollision())
	{
		Test.AddError(TEXT("T-ENG-28 Berth missing required components"));
		return;
	}
	Test.TestEqual(FString::Printf(TEXT("T-ENG-28 %s moving hull is NoCollision"), *Berth->GetBerthId()),
	               static_cast<uint8>(Berth->GetHullMeshComponent()->GetCollisionEnabled()),
	               static_cast<uint8>(ECollisionEnabled::NoCollision));
	Test.TestEqual(FString::Printf(TEXT("T-ENG-28 %s stationary envelope is BlockAll"), *Berth->GetBerthId()),
	               Berth->GetStationaryEnvelopeCollision()->GetCollisionProfileName(),
	               UCollisionProfile::BlockAll_ProfileName);

	const FTransform EnvBefore = Berth->GetStationaryEnvelopeCollision()->GetComponentTransform();
	const FVector RootLoc = Berth->GetActorLocation();
	const int32 SettingIdx = Berth->GetWaterSettingIndex();
	for (const double Phase : {0.0, 1.25, 2.5, 4.0, 6.0})
	{
		Berth->ApplyMotionPose(Motion, Phase);
		const double ExpectedHeave = Motion.EvaluateWaveHeightCm(Phase, RootLoc.X, RootLoc.Y, SettingIdx);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s waterline heave error <= 3 cm"), *Berth->GetBerthId()),
		              FMath::Abs(Berth->GetLastHeaveCm() - ExpectedHeave) <= 3.0);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s tilt clamped <= 1.5 deg"), *Berth->GetBerthId()),
		              FMath::Abs(Berth->GetLastPitchDeg()) <= 1.5 + 1e-4 &&
		                  FMath::Abs(Berth->GetLastRollDeg()) <= 1.5 + 1e-4);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s stationary envelope fixed"), *Berth->GetBerthId()),
		              Berth->GetStationaryEnvelopeCollision()->GetComponentTransform().Equals(EnvBefore, 1e-3));

		const FVector LineAStart = Berth->EvaluateMooringLinePoint(false, 0.0, Motion);
		const FVector LineBStart = Berth->EvaluateMooringLinePoint(true, 0.0, Motion);
		const FVector LineAMid = Berth->EvaluateMooringLinePoint(false, 0.5, Motion);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s LineA socket error <= 1 cm"), *Berth->GetBerthId()),
		              FVector::Dist(LineAStart, Berth->GetLineASocketWorldLocation()) <= 1.0);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s LineB socket error <= 1 cm"), *Berth->GetBerthId()),
		              FVector::Dist(LineBStart, Berth->GetLineBSocketWorldLocation()) <= 1.0);
		Test.TestTrue(FString::Printf(TEXT("T-ENG-28 %s mooring midspan stays above water"), *Berth->GetBerthId()),
		              LineAMid.Z > 0.0);
	}
}

void AuditBerthRetreatAndLifetimeT28(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs,
                                     AMurimBerthActor* SampleBerth)
{
	if (SampleBerth && SampleBerth->GetStationaryEnvelopeCollision())
	{
		const FBoxSphereBounds EnvBounds = SampleBerth->GetStationaryEnvelopeCollision()->Bounds;
		const FVector OutsideStart = EnvBounds.Origin + FVector(0.0, 0.0, EnvBounds.BoxExtent.Z + 120.0);
		const FVector RetreatEnd = OutsideStart + FVector(0.0, 0.0, 140.0);
		FHitResult RetreatHit;
		const bool bRetreatBlocked = Refs.World->SweepSingleByChannel(
		    RetreatHit, OutsideStart, RetreatEnd, FQuat::Identity, ECC_MurimGhostCamera,
		    FCollisionShape::MakeSphere(
		        static_cast<float>(Refs.GhostCamera->GetCameraConfig().CollisionSphereRadiusCm)));
		Test.TestFalse(TEXT("T-ENG-28 Ghost camera safe retreat >= 100 cm outside berth envelope"), bRetreatBlocked);
	}

	int32 CityIsmWithCustomData = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		TArray<UInstancedStaticMeshComponent*> Isms;
		It->GetComponents<UInstancedStaticMeshComponent>(Isms);
		for (const UInstancedStaticMeshComponent* Ism : Isms)
		{
			if (Ism && Ism->GetInstanceCount() > 0 && Ism->NumCustomDataFloats >= 3)
			{
				++CityIsmWithCustomData;
			}
		}
	}
	Test.TestTrue(TEXT("T-ENG-28 City ISMs expose >= 3 per-instance custom floats"), CityIsmWithCustomData > 0);

	const int32 CountBefore = Refs.TW->GetRegisteredBerthCount();
	AMurimBerthActor* TempBerth =
	    Refs.World->SpawnActor<AMurimBerthActor>(FVector(-20000.0, 1500.0, 0.0), FRotator::ZeroRotator);
	if (TempBerth)
	{
		TempBerth->ConfigureBerth(TEXT("BRTH_LIFETIME_TMP"), 1, 420.0f, 140.0f, 240.0f,
		                          FVector(-20420.0, 1200.0, 160.0), FVector(-19580.0, 1200.0, 160.0));
		Test.TestEqual(TEXT("T-ENG-28 Temp berth registered"), Refs.TW->GetRegisteredBerthCount(), CountBefore + 1);
		TempBerth->Destroy();
		Test.TestEqual(TEXT("T-ENG-28 Temp berth unregistered cleanly on EndPlay"), Refs.TW->GetRegisteredBerthCount(),
		               CountBefore);
	}
}

AStaticMeshActor* SpawnTemporaryOccluderCubeT29(UWorld* World, const FVector& Location, const FRotator& Rotation,
                                                const FVector& Scale)
{
	if (!World)
	{
		return nullptr;
	}
	AStaticMeshActor* Wall = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), Location, Rotation);
	if (Wall && Wall->GetStaticMeshComponent())
	{
		UStaticMesh* CubeMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		FinishIntegrationStaticMeshCompilation(CubeMesh);
		Wall->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
		Wall->GetStaticMeshComponent()->SetStaticMesh(CubeMesh);
		Wall->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		Wall->SetActorScale3D(Scale);
	}
	return Wall;
}

void AuditVisibilityAndLabelControlsT29(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
{
	const AActor* SubjectActor = nullptr;
	FVector SubjectPos = FVector::ZeroVector;
	for (TActorIterator<AActor> It(Refs.World); It && !SubjectActor; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		TArray<UStaticMeshComponent*> Comps;
		Actor->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (Mesh && Mesh->GetName().StartsWith(TEXT("SM_Landmark_")))
			{
				SubjectActor = Actor;
				if (const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp))
				{
					if (Ism->GetInstanceCount() > 0)
					{
						FTransform InstXf;
						Ism->GetInstanceTransform(0, InstXf, true);
						SubjectPos = InstXf.TransformPosition(Mesh->GetBounds().Origin);
						break;
					}
				}
				SubjectPos = Comp->Bounds.Origin;
				break;
			}
		}
	}
	Test.TestNotNull(TEXT("T-ENG-29 Located landmark subject for visibility probe"), SubjectActor);
	if (!SubjectActor)
	{
		return;
	}

	const FVector VantagePos = SubjectPos + FVector(-450.0, 0.0, 180.0);
	const FVector MidPos = (VantagePos + SubjectPos) * 0.5;
	const FRotator LookRot = (SubjectPos - VantagePos).Rotation();

	AStaticMeshActor* Occluder = SpawnTemporaryOccluderCubeT29(Refs.World, MidPos, LookRot, FVector(0.5, 6.0, 6.0));
	FHitResult OccHit;
	const bool bOccluded = Refs.World->LineTraceSingleByChannel(OccHit, VantagePos, SubjectPos, ECC_Visibility);
	Test.TestTrue(TEXT("T-ENG-29 Intentional occluder detected on landmark visibility probe"),
	              bOccluded && OccHit.GetActor() == Occluder);
	if (Occluder)
	{
		Occluder->Destroy();
	}

	const EMurimDistrictId ActualDistrict =
	    Refs.TW->GetDistrictModel().ResolveDistrictStateless(VantagePos.X, VantagePos.Y);
	const FString ActualLabel = Refs.TW->GetDistrictModel().GetDistrictDisplayName(ActualDistrict);
	const EMurimDistrictId WrongDistrict = (ActualDistrict == EMurimDistrictId::D1_TwinFordWharves)
	                                           ? EMurimDistrictId::D6_HarborShrine
	                                           : EMurimDistrictId::D1_TwinFordWharves;
	const FString WrongLabel = Refs.TW->GetDistrictModel().GetDistrictDisplayName(WrongDistrict);
	Test.TestNotEqual(TEXT("T-ENG-29 Wrong district label control rejected"), WrongLabel, ActualLabel);
}

void AuditDirectLightLeakControlT29(FAutomationTestBase& Test, UWorld* World)
{
	const FVector LightPos(-15000.0, -5000.0, 4000.0);
	const FVector WallPos(-14800.0, -5000.0, 4000.0);
	const FVector BlockedReceiver(-14600.0, -5000.0, 4000.0);
	const FVector OpenReceiver(-15000.0, -4700.0, 4000.0);

	AStaticMeshActor* OpaqueWall =
	    SpawnTemporaryOccluderCubeT29(World, WallPos, FRotator::ZeroRotator, FVector(0.4, 6.0, 6.0));
	FHitResult BlockedHit;
	const bool bWallBlocksDirectLight =
	    World->LineTraceSingleByChannel(BlockedHit, LightPos, BlockedReceiver, ECC_Visibility);
	Test.TestTrue(TEXT("T-ENG-29 Opaque wall blocks direct light probe (0 leak)"),
	              bWallBlocksDirectLight && BlockedHit.GetActor() == OpaqueWall);

	FHitResult OpenHit;
	const bool bOpeningBlocked = World->LineTraceSingleByChannel(OpenHit, LightPos, OpenReceiver, ECC_Visibility);
	Test.TestFalse(TEXT("T-ENG-29 Unobstructed opening positive control passes light"), bOpeningBlocked);

	if (OpaqueWall)
	{
		OpaqueWall->Destroy();
	}
}
} // namespace

// T-ENG-28: Full-assembly moored berth motion extrema, stationary collision bounds, mooring sag & registration
// lifetime.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinBerthsAndMotionAuditT28Test,
                                 "MurimGame.Integration.T_ENG_28_ShuangjinBerthsMotionAndContactAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinBerthsAndMotionAuditT28Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}
	Refs.UI->GetTitleScreenWidget()->ClickStart();

	TestEqual(TEXT("T-ENG-28 Registered AMurimBerthActor count == 84"), Refs.TW->GetRegisteredBerthCount(),
	          MurimConfigLimits::ExpectedBerths);

	int32 AuditedCount = 0;
	AMurimBerthActor* SampleBerth = nullptr;
	const FMurimMotionModel& Motion = Refs.TW->GetMotionModel();
	for (TActorIterator<AMurimBerthActor> It(Refs.World); It; ++It)
	{
		AMurimBerthActor* Berth = *It;
		if (!Berth)
		{
			continue;
		}
		++AuditedCount;
		if (!SampleBerth)
		{
			SampleBerth = Berth;
		}
		AuditSingleBerthExtremaT28(*this, Berth, Motion);
	}
	TestEqual(TEXT("T-ENG-28 World AMurimBerthActor count == 84"), AuditedCount, MurimConfigLimits::ExpectedBerths);
	AuditBerthRetreatAndLifetimeT28(*this, Refs, SampleBerth);

	// Audit 25 ART-023 SM_Port_* designs, boat-shed placement strictly D1/D2 water-level, 84 berths 12/16/20/24/12
	// across 18 designs, 16 motion categories
#if WITH_EDITOR
	if (IAssetRegistry* Registry = IAssetRegistry::Get())
	{
		TArray<FAssetData> SjAssets;
		Registry->GetAssetsByPath(FName(TEXT("/Game/Environment/Shuangjin")), SjAssets, true);
		TSet<FName> PortDesigns;
		for (const FAssetData& Asset : SjAssets)
		{
			if (Asset.AssetName.ToString().StartsWith(TEXT("SM_Port_")))
			{
				PortDesigns.Add(Asset.AssetName);
			}
		}
		TestEqual(TEXT("T-ENG-28 25 ART-023 SM_Port_* designs present"), PortDesigns.Num(), 25);
	}
#endif
	int32 BoatShedCount = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		TArray<UStaticMeshComponent*> Comps;
		It->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (!Mesh || !Mesh->GetName().StartsWith(TEXT("SM_Port_BoatShed_")))
			{
				continue;
			}
			auto VerifyBoatShedLoc = [this, &Refs, &BoatShedCount](const FVector& Loc)
			{
				++BoatShedCount;
				const EMurimDistrictId D = Refs.TW->GetDistrictModel().ResolveDistrictStateless(Loc.X, Loc.Y);
				TestTrue(TEXT("T-ENG-28 BoatShed strictly in D1/D2 (0 in D3-D6)"),
				         D == EMurimDistrictId::D1_TwinFordWharves || D == EMurimDistrictId::D2_CanalMarket);
				TestTrue(TEXT("T-ENG-28 BoatShed sits at water level Z in [-50, 100], X < -4000, Y in [-24000, 14000]"),
				         Loc.Z >= -50.0 && Loc.Z <= 100.0 && Loc.X < -4000.0 && Loc.Y >= -24000.0 && Loc.Y <= 14000.0);
			};
			if (const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Comp))
			{
				for (int32 I = 0; I < Ism->GetInstanceCount(); ++I)
				{
					FTransform Xf;
					Ism->GetInstanceTransform(I, Xf, true);
					VerifyBoatShedLoc(Xf.GetLocation());
				}
			}
			else
			{
				VerifyBoatShedLoc(Comp->GetComponentLocation());
			}
		}
	}
	TestTrue(TEXT("T-ENG-28 BoatShed instances >= 3"), BoatShedCount >= 3);

	TArray<TSharedPtr<FJsonObject>> BerthRows;
	if (LoadV3PartitionRows(TEXT("Berths"), BerthRows, *this))
	{
		int32 JunkCount = 0, MerchantCount = 0, FishingCount = 0, SampanCount = 0, UtilityCount = 0;
		TSet<FString> VesselDesigns;
		for (const TSharedPtr<FJsonObject>& Row : BerthRows)
		{
			FString Design;
			Row->TryGetStringField(TEXT("design"), Design);
			VesselDesigns.Add(Design);
			if (Design.Contains(TEXT("_Junk_")))
			{
				++JunkCount;
			}
			else if (Design.Contains(TEXT("_Merchant_")))
			{
				++MerchantCount;
			}
			else if (Design.Contains(TEXT("_Fishing_")))
			{
				++FishingCount;
			}
			else if (Design.Contains(TEXT("_Sampan_")))
			{
				++SampanCount;
			}
			else if (Design.Contains(TEXT("_Utility_")))
			{
				++UtilityCount;
			}
		}
		TestEqual(TEXT("T-ENG-28 Berths rows == 84"), BerthRows.Num(), 84);
		TestEqual(TEXT("T-ENG-28 Junk berths == 12"), JunkCount, 12);
		TestEqual(TEXT("T-ENG-28 Merchant berths == 16"), MerchantCount, 16);
		TestEqual(TEXT("T-ENG-28 Fishing berths == 20"), FishingCount, 20);
		TestEqual(TEXT("T-ENG-28 Sampan berths == 24"), SampanCount, 24);
		TestEqual(TEXT("T-ENG-28 Utility berths == 12"), UtilityCount, 12);
		TestEqual(TEXT("T-ENG-28 Distinct vessel designs == 18"), VesselDesigns.Num(), 18);
	}
	TestEqual(TEXT("T-ENG-28 MotionCategoryCount == 16"), FMurimMotionModel::MotionCategoryCount, 16);

	return !HasAnyErrors();
}

// T-ENG-29: Visibility probes, intentional occluder rejection, wrong label detection & direct light-leak wall controls.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinVisibilityAndLightLeakAuditT29Test,
                                 "MurimGame.Integration.T_ENG_29_VisibilityProbesOccludersAndLightLeakAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinVisibilityAndLightLeakAuditT29Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}
	Refs.UI->GetTitleScreenWidget()->ClickStart();

	AuditVisibilityAndLabelControlsT29(*this, Refs);
	AuditDirectLightLeakControlT29(*this, Refs.World);

	int32 SJShellCount = 0;
	for (TActorIterator<AActor> It(Refs.World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!Actor || !Actor->ActorHasTag(FName(TEXT("SJShell"))))
		{
			continue;
		}
		++SJShellCount;
		const FBox Bounds = Actor->GetComponentsBoundingBox(true);
		TestTrue(
		    FString::Printf(TEXT("T-ENG-29 SJShell %s foundation extends >= 20 cm below floor Z"), *Actor->GetName()),
		    Bounds.IsValid && Bounds.Min.Z <= Actor->GetActorLocation().Z - 19.5);
	}
	TestTrue(TEXT("T-ENG-29 SJShell actors audited >= 1"), SJShellCount >= 1);

	return !HasAnyErrors();
}

namespace
{
void AuditConnectivesAndPavingExclusionT31(FAutomationTestBase& Test, UWorld* World)
{
	TArray<TSharedPtr<FJsonObject>> ConnRows;
	if (!LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test))
	{
		return;
	}
	TSet<FString> ExpectedConnDesigns;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString ConnId, Design, Subfamily;
		double HeadroomCm = 0.0;
		Row->TryGetStringField(TEXT("id"), ConnId);
		Row->TryGetStringField(TEXT("design"), Design);
		Row->TryGetStringField(TEXT("subfamily"), Subfamily);
		Row->TryGetNumberField(TEXT("headroomClearCm"), HeadroomCm);
		ExpectedConnDesigns.Add(Design);
		if (Subfamily == TEXT("Paifang"))
		{
			Test.TestTrue(FString::Printf(TEXT("T-ENG-31 Paifang %s headroom >= 320 cm"), *ConnId),
			              HeadroomCm >= 320.0 - 1e-3);
		}
		else if (HeadroomCm > 0.0)
		{
			Test.TestTrue(FString::Printf(TEXT("T-ENG-31 Connective %s headroom >= 260 cm"), *ConnId),
			              HeadroomCm >= 260.0 - 1e-3);
		}
	}

	Test.TestEqual(TEXT("T-ENG-31 Connectives count == 131"), ConnRows.Num(), MurimConfigLimits::ExpectedConnectives);
	Test.TestEqual(TEXT("T-ENG-31 Unique ART-033 connective designs == 68"), ExpectedConnDesigns.Num(),
	               MurimConfigLimits::ExpectedUniqueConnectiveDesigns);

	FVector2D ConnD3103Center(0.0, 0.0);
	FVector2D ConnD3015Center(0.0, 0.0);
	bool bFoundConnD3103 = false;
	bool bFoundConnD3015 = false;
	for (const TSharedPtr<FJsonObject>& Row : ConnRows)
	{
		FString ConnId;
		const TArray<TSharedPtr<FJsonValue>>* Ctr = nullptr;
		if (!Row->TryGetStringField(TEXT("id"), ConnId) || !Row->TryGetArrayField(TEXT("centerCm"), Ctr) || !Ctr ||
		    Ctr->Num() < 2)
		{
			continue;
		}
		if (ConnId == TEXT("CONN_D3_103"))
		{
			ConnD3103Center = FVector2D((*Ctr)[0]->AsNumber(), (*Ctr)[1]->AsNumber());
			bFoundConnD3103 = true;
		}
		else if (ConnId == TEXT("CONN_D3_015"))
		{
			ConnD3015Center = FVector2D((*Ctr)[0]->AsNumber(), (*Ctr)[1]->AsNumber());
			bFoundConnD3015 = true;
		}
	}
	Test.TestTrue(TEXT("T-ENG-31 Found relocated CONN_D3_103 and CONN_D3_015"), bFoundConnD3103 && bFoundConnD3015);
	if (bFoundConnD3103 && bFoundConnD3015)
	{
		const double PaifangClearanceCm = FVector2D::Distance(ConnD3103Center, ConnD3015Center);
		Test.TestTrue(
		    FString::Printf(TEXT("T-ENG-31 CONN_D3_103 >= 2000 cm clear of CONN_D3_015 (got %.1f cm)"),
		                    PaifangClearanceCm),
		    PaifangClearanceCm >= 2000.0);
	}

	TSet<FString> PlacedConnDesigns;
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		TArray<UStaticMeshComponent*> Comps;
		It->GetComponents<UStaticMeshComponent>(Comps);
		for (const UStaticMeshComponent* Comp : Comps)
		{
			const UStaticMesh* Mesh = Comp ? Comp->GetStaticMesh() : nullptr;
			if (Mesh && Mesh->GetName().StartsWith(TEXT("SM_Conn_")))
			{
				PlacedConnDesigns.Add(Mesh->GetName());
			}
		}
	}
	for (const FString& Design : ExpectedConnDesigns)
	{
		Test.TestTrue(FString::Printf(TEXT("T-ENG-31 ART-033 %s placed in L_Shuangjin"), *Design),
		              PlacedConnDesigns.Contains(Design));
	}

#if WITH_EDITORONLY_DATA
	UTexture2D* PavingTex = LoadObject<UTexture2D>(
	    nullptr,
	    TEXT("/Game/Environment/Shuangjin/Ground/T_Shuangjin_Mask_PavingExclude.T_Shuangjin_Mask_PavingExclude"));
	TArray64<uint8> Bytes;
	const bool bHasPaving = PavingTex && PavingTex->Source.GetSizeX() == 1009 && PavingTex->Source.GetSizeY() == 1009 &&
	                        PavingTex->Source.GetMipData(Bytes, 0) && !Bytes.IsEmpty();
	Test.TestTrue(TEXT("T-ENG-31 Loaded 1009x1009 T_Shuangjin_Mask_PavingExclude mip data"), bHasPaving);
	if (bHasPaving)
	{
		const ETextureSourceFormat Fmt = PavingTex->Source.GetFormat();
		int32 FoliageOnPaving = 0;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			TArray<UInstancedStaticMeshComponent*> Isms;
			It->GetComponents<UInstancedStaticMeshComponent>(Isms);
			for (const UInstancedStaticMeshComponent* Ism : Isms)
			{
				const UStaticMesh* Mesh = Ism ? Ism->GetStaticMesh() : nullptr;
				if (!Mesh)
				{
					continue;
				}
				const FString MName = Mesh->GetName();
				if (!MName.StartsWith(TEXT("SM_Groundcover_")) && !MName.StartsWith(TEXT("SM_Tree_")) &&
				    !MName.StartsWith(TEXT("SM_Bamboo_")))
				{
					continue;
				}
				for (int32 I = 0; I < Ism->GetInstanceCount(); ++I)
				{
					FTransform Xf;
					Ism->GetInstanceTransform(I, Xf, true);
					const FVector L = Xf.GetLocation();
					const int32 Col = 504 + FMath::RoundToInt(L.X / 100.0);
					const int32 Row = 504 + FMath::RoundToInt(L.Y / 100.0);
					if (Col < 0 || Col >= 1009 || Row < 0 || Row >= 1009)
					{
						continue;
					}
					const int64 Idx = static_cast<int64>(Row) * 1009 + Col;
					uint8 Val = 0;
					if (Fmt == TSF_G8 && Idx < Bytes.Num())
					{
						Val = Bytes[Idx];
					}
					else if (Fmt == TSF_BGRA8 && (Idx * 4 + 2) < Bytes.Num())
					{
						Val = Bytes[Idx * 4 + 2];
					}
					if (Val >= 128)
					{
						++FoliageOnPaving;
					}
				}
			}
		}
		Test.TestEqual(TEXT("T-ENG-31 Zero foliage instances on PavingExclude >= 128"), FoliageOnPaving, 0);
	}
#endif
}

void AuditSplineSlopesAndCorridorGapsT31(FAutomationTestBase& Test, UWorld* World)
{
	TArray<TSharedPtr<FJsonObject>> LotRows, LinkRows, ConnRows, StallRows, SceneRows;
	if (!LoadV3PartitionRows(TEXT("Lots"), LotRows, Test) || !LoadV3PartitionRows(TEXT("Links"), LinkRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Stalls"), StallRows, Test) || !LoadV3PartitionRows(TEXT("Scenes"), SceneRows, Test))
	{
		return;
	}
	TArray<FVector2D> StandingCenters;
	for (const TSharedPtr<FJsonObject>& Row : LotRows)
	{
		FString Kind;
		Row->TryGetStringField(TEXT("kind"), Kind);
		const TArray<TSharedPtr<FJsonValue>>* C = nullptr;
		if ((Kind == TEXT("Modular") || Kind == TEXT("Landmark")) && Row->TryGetArrayField(TEXT("centerCm"), C) && C &&
		    C->Num() >= 2)
		{
			StandingCenters.Emplace((*C)[0]->AsNumber(), (*C)[1]->AsNumber());
		}
	}
	auto AppendCenters = [&StandingCenters](const TArray<TSharedPtr<FJsonObject>>& Rows)
	{
		for (const TSharedPtr<FJsonObject>& Row : Rows)
		{
			const TArray<TSharedPtr<FJsonValue>>* C = nullptr;
			if (Row->TryGetArrayField(TEXT("centerCm"), C) && C && C->Num() >= 2)
			{
				StandingCenters.Emplace((*C)[0]->AsNumber(), (*C)[1]->AsNumber());
			}
		}
	};
	AppendCenters(ConnRows);
	AppendCenters(StallRows);
	AppendCenters(SceneRows);

	int32 SteepExposedCount = 0;
	double WorstCorridorGapCm = 0.0;
	auto CheckSlopeAtPoint = [World, &SteepExposedCount](const FVector& Pt)
	{
		FHitResult GroundHit;
		if (World->LineTraceSingleByChannel(GroundHit, Pt + FVector(0.0, 0.0, 120.0), Pt - FVector(0.0, 0.0, 400.0),
		                                    ECC_Visibility))
		{
			if (const AActor* HitAct = GroundHit.GetActor())
			{
				if (HitAct->GetClass()->GetName().Contains(TEXT("Landscape")) &&
				    GroundHit.ImpactNormal.Z < 0.95105 - 0.01)
				{
					++SteepExposedCount;
				}
			}
		}
	};
	for (const TSharedPtr<FJsonObject>& Link : LinkRows)
	{
		FString Kind;
		Link->TryGetStringField(TEXT("kind"), Kind);
		const bool bLinearCorridor =
		    (Kind == TEXT("street") || Kind == TEXT("alley") || Kind == TEXT("quay") || Kind == TEXT("stair_street"));
		if (Kind == TEXT("hub"))
		{
			const TArray<TSharedPtr<FJsonValue>>* HubCenter = nullptr;
			if (Link->TryGetArrayField(TEXT("centerCm"), HubCenter) && HubCenter && HubCenter->Num() >= 3)
			{
				CheckSlopeAtPoint(
				    FVector((*HubCenter)[0]->AsNumber(), (*HubCenter)[1]->AsNumber(), (*HubCenter)[2]->AsNumber()));
			}
			continue;
		}
		if (!bLinearCorridor)
		{
			continue;
		}
		const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
		if (!Link->TryGetArrayField(TEXT("pointsCm"), Pts) || !Pts)
		{
			continue;
		}
		for (const TSharedPtr<FJsonValue>& PtVal : *Pts)
		{
			const TArray<TSharedPtr<FJsonValue>>* Coords = nullptr;
			if (!PtVal.IsValid() || !PtVal->TryGetArray(Coords) || !Coords || Coords->Num() < 3)
			{
				continue;
			}
			const FVector Pt((*Coords)[0]->AsNumber(), (*Coords)[1]->AsNumber(), (*Coords)[2]->AsNumber());
			CheckSlopeAtPoint(Pt);
			double NearestCm = TNumericLimits<double>::Max();
			for (const FVector2D& LC : StandingCenters)
			{
				NearestCm = FMath::Min(NearestCm, FVector2D::Distance(FVector2D(Pt.X, Pt.Y), LC));
			}
			WorstCorridorGapCm = FMath::Max(WorstCorridorGapCm, NearestCm);
		}
	}
	Test.TestEqual(TEXT("T-ENG-31 Zero exposed Landscape slopes > 18 deg on street/alley/quay/hub splines"),
	               SteepExposedCount, 0);
	Test.TestTrue(FString::Printf(TEXT("T-ENG-31 Max corridor gap <= 3500 cm (got %.1f)"), WorstCorridorGapCm),
	              WorstCorridorGapCm <= 3500.0);
}

double ComputePolylineMaxD3GapCm(const TArray<FVector2D>& Poly, double WidthCm,
                                 const TArray<TPair<FVector2D, double>>& D3Lots)
{
	double TotalLen = 0.0;
	for (int32 I = 0; I + 1 < Poly.Num(); ++I)
	{
		TotalLen += FVector2D::Distance(Poly[I], Poly[I + 1]);
	}
	if (Poly.Num() < 2 || TotalLen < 1500.0)
	{
		return 0.0;
	}
	TArray<TPair<double, double>> Intervals;
	for (const TPair<FVector2D, double>& Lot : D3Lots)
	{
		double BestDist = TNumericLimits<double>::Max();
		double BestAlong = 0.0;
		double Accum = 0.0;
		for (int32 I = 0; I + 1 < Poly.Num(); ++I)
		{
			const FVector2D AB = Poly[I + 1] - Poly[I];
			const double SegLen = AB.Size();
			const double T = SegLen > 1e-6
			                     ? FMath::Clamp(FVector2D::DotProduct(Lot.Key - Poly[I], AB) / (SegLen * SegLen), 0.0, 1.0)
			                     : 0.0;
			const double Dist = FVector2D::Distance(Lot.Key, Poly[I] + AB * T);
			if (Dist < BestDist)
			{
				BestDist = Dist;
				BestAlong = Accum + SegLen * T;
			}
			Accum += SegLen;
		}
		if (BestDist <= Lot.Value + WidthCm * 0.5 + 900.0)
		{
			Intervals.Emplace(FMath::Max(0.0, BestAlong - Lot.Value), FMath::Min(TotalLen, BestAlong + Lot.Value));
		}
	}
	Intervals.Sort([](const TPair<double, double>& A, const TPair<double, double>& B)
	               { return A.Key != B.Key ? A.Key < B.Key : A.Value < B.Value; });
	double Cursor = 0.0;
	double MaxGap = 0.0;
	for (const TPair<double, double>& Iv : Intervals)
	{
		if (Iv.Key - Cursor > 1.0)
		{
			MaxGap = FMath::Max(MaxGap, Iv.Key - Cursor);
		}
		Cursor = FMath::Max(Cursor, Iv.Value);
	}
	return TotalLen - Cursor > 1.0 ? FMath::Max(MaxGap, TotalLen - Cursor) : MaxGap;
}

void AuditD3CorridorGapsT31(FAutomationTestBase& Test)
{
	TArray<TSharedPtr<FJsonObject>> LotRows, LinkRows;
	if (!LoadV3PartitionRows(TEXT("Lots"), LotRows, Test) || !LoadV3PartitionRows(TEXT("Links"), LinkRows, Test))
	{
		return;
	}
	TArray<TPair<FVector2D, double>> D3Lots;
	for (const TSharedPtr<FJsonObject>& Row : LotRows)
	{
		FString DistrictId;
		const TArray<TSharedPtr<FJsonValue>>* Ctr = nullptr;
		if (!Row->TryGetStringField(TEXT("districtId"), DistrictId) || DistrictId != TEXT("D3_GuildCustoms") ||
		    !Row->TryGetArrayField(TEXT("centerCm"), Ctr) || !Ctr || Ctr->Num() < 2)
		{
			continue;
		}
		double HalfSpan = 300.0;
		const TArray<TSharedPtr<FJsonValue>>* Foot = nullptr;
		if (Row->TryGetArrayField(TEXT("footprintCm"), Foot) && Foot && Foot->Num() > 0)
		{
			HalfSpan = 0.0;
			for (const TSharedPtr<FJsonValue>& PtVal : *Foot)
			{
				const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
				if (PtVal.IsValid() && PtVal->TryGetArray(Pair) && Pair && Pair->Num() >= 2)
				{
					HalfSpan = FMath::Max(HalfSpan,
					                      FMath::Sqrt(FMath::Square((*Pair)[0]->AsNumber()) +
					                                  FMath::Square((*Pair)[1]->AsNumber())));
				}
			}
		}
		D3Lots.Emplace(FVector2D((*Ctr)[0]->AsNumber(), (*Ctr)[1]->AsNumber()), HalfSpan);
	}
	int32 D3CorridorGapsOver15m = 0;
	double WorstD3CorridorGapCm = 0.0;
	for (const TSharedPtr<FJsonObject>& Link : LinkRows)
	{
		FString Id, Kind;
		Link->TryGetStringField(TEXT("id"), Id);
		Link->TryGetStringField(TEXT("kind"), Kind);
		const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
		if (!Id.StartsWith(TEXT("LNK_D3_")) ||
		    (Kind != TEXT("street") && Kind != TEXT("alley") && Kind != TEXT("quay") && Kind != TEXT("stair_street")) ||
		    !Link->TryGetArrayField(TEXT("pointsCm"), Pts) || !Pts || Pts->Num() < 2)
		{
			continue;
		}
		double WidthCm = 500.0;
		Link->TryGetNumberField(TEXT("widthCm"), WidthCm);
		TArray<FVector2D> Poly;
		Poly.Reserve(Pts->Num());
		for (const TSharedPtr<FJsonValue>& PtVal : *Pts)
		{
			const TArray<TSharedPtr<FJsonValue>>* Coords = nullptr;
			if (PtVal.IsValid() && PtVal->TryGetArray(Coords) && Coords && Coords->Num() >= 2)
			{
				Poly.Emplace((*Coords)[0]->AsNumber(), (*Coords)[1]->AsNumber());
			}
		}
		const double LinkMaxGap = ComputePolylineMaxD3GapCm(Poly, WidthCm, D3Lots);
		WorstD3CorridorGapCm = FMath::Max(WorstD3CorridorGapCm, LinkMaxGap);
		if (LinkMaxGap >= 1500.0)
		{
			++D3CorridorGapsOver15m;
		}
	}
	Test.TestEqual(FString::Printf(TEXT("T-ENG-31 Zero D3 corridor gaps >= 1500 cm (worst %.1f cm)"),
	                               WorstD3CorridorGapCm),
	               D3CorridorGapsOver15m, 0);
}

void AuditD5DryLandVoidsT31(FAutomationTestBase& Test)
{
	TArray<TSharedPtr<FJsonObject>> CoverRows, ConnRows, StallRows, SceneRows, LinkRows;
	if (!LoadV3PartitionRows(TEXT("Cover"), CoverRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Connectives"), ConnRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Stalls"), StallRows, Test) ||
	    !LoadV3PartitionRows(TEXT("Scenes"), SceneRows, Test) || !LoadV3PartitionRows(TEXT("Links"), LinkRows, Test))
	{
		return;
	}
	TArray<FBox2D> D5Boxes;
	for (const TSharedPtr<FJsonObject>& Row : CoverRows)
	{
		FString Id;
		const TArray<TSharedPtr<FJsonValue>>* B = nullptr;
		if (Row->TryGetStringField(TEXT("id"), Id) && Id.Contains(TEXT("_D5_")) &&
		    Row->TryGetArrayField(TEXT("boxCm"), B) && B && B->Num() >= 5)
		{
			D5Boxes.Emplace(FVector2D((*B)[0]->AsNumber(), (*B)[1]->AsNumber()),
			                FVector2D((*B)[3]->AsNumber(), (*B)[4]->AsNumber()));
		}
	}
	TArray<FVector2D> D5Points;
	auto CollectCenters = [&D5Points](const TArray<TSharedPtr<FJsonObject>>& Rows, const TCHAR* Prefix)
	{
		for (const TSharedPtr<FJsonObject>& Row : Rows)
		{
			FString Id;
			const TArray<TSharedPtr<FJsonValue>>* C = nullptr;
			if (Row->TryGetStringField(TEXT("id"), Id) && Id.StartsWith(Prefix) &&
			    Row->TryGetArrayField(TEXT("centerCm"), C) && C && C->Num() >= 2)
			{
				D5Points.Emplace((*C)[0]->AsNumber(), (*C)[1]->AsNumber());
			}
		}
	};
	CollectCenters(ConnRows, TEXT("CONN_D5_"));
	CollectCenters(StallRows, TEXT("STL_D5_"));
	CollectCenters(SceneRows, TEXT("SCN_D5_"));

	TArray<TPair<FVector2D, FVector2D>> D5Segs;
	for (const TSharedPtr<FJsonObject>& Row : LinkRows)
	{
		FString Id, Kind;
		Row->TryGetStringField(TEXT("id"), Id);
		Row->TryGetStringField(TEXT("kind"), Kind);
		if (Kind == TEXT("hub") && Id.StartsWith(TEXT("HUB_D5_")))
		{
			const TArray<TSharedPtr<FJsonValue>>* C = nullptr;
			if (Row->TryGetArrayField(TEXT("centerCm"), C) && C && C->Num() >= 2)
			{
				D5Points.Emplace((*C)[0]->AsNumber(), (*C)[1]->AsNumber());
			}
			continue;
		}
		if (!Id.StartsWith(TEXT("LNK_D5_")) || (Kind != TEXT("alley") && Kind != TEXT("stair_street")))
		{
			continue;
		}
		const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
		if (!Row->TryGetArrayField(TEXT("pointsCm"), Pts) || !Pts || Pts->Num() < 2)
		{
			continue;
		}
		for (int32 I = 0; I + 1 < Pts->Num(); ++I)
		{
			const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
			const TArray<TSharedPtr<FJsonValue>>* B = nullptr;
			if ((*Pts)[I]->TryGetArray(A) && (*Pts)[I + 1]->TryGetArray(B) && A && B && A->Num() >= 2 && B->Num() >= 2)
			{
				D5Segs.Emplace(FVector2D((*A)[0]->AsNumber(), (*A)[1]->AsNumber()),
				               FVector2D((*B)[0]->AsNumber(), (*B)[1]->AsNumber()));
			}
		}
	}

	int32 VoidCount = 0;
	double WorstDistCm = 0.0;
	for (double X = 15200.0; X <= 23200.0; X += 400.0)
	{
		for (double Y = -27400.0; Y <= 15200.0; Y += 400.0)
		{
			const FVector2D P(X, Y);
			double Best = TNumericLimits<double>::Max();
			for (const FBox2D& Box : D5Boxes)
			{
				const double Dx = FMath::Max3(Box.Min.X - X, 0.0, X - Box.Max.X);
				const double Dy = FMath::Max3(Box.Min.Y - Y, 0.0, Y - Box.Max.Y);
				Best = FMath::Min(Best, FMath::Sqrt(Dx * Dx + Dy * Dy));
			}
			for (const FVector2D& Q : D5Points)
			{
				Best = FMath::Min(Best, FVector2D::Distance(P, Q));
			}
			for (const TPair<FVector2D, FVector2D>& Seg : D5Segs)
			{
				const FVector2D AB = Seg.Value - Seg.Key;
				const double LenSq = AB.SizeSquared();
				const double T = LenSq > 1e-6 ? FMath::Clamp(FVector2D::DotProduct(P - Seg.Key, AB) / LenSq, 0.0, 1.0)
				                              : 0.0;
				Best = FMath::Min(Best, FVector2D::Distance(P, Seg.Key + AB * T));
			}
			WorstDistCm = FMath::Max(WorstDistCm, Best);
			if (Best >= 1400.0)
			{
				++VoidCount;
			}
		}
	}
	Test.TestEqual(FString::Printf(TEXT("T-ENG-31 Zero D5 dry voids >= 14 m (worst %.1f cm)"), WorstDistCm), VoidCount,
	               0);
}

void AuditMultiSiteVfxAndPt30ParityRaycastsT31(FAutomationTestBase& Test, FMurimIntegrationRefs& Refs)
{
	TSet<FName> ActiveDistricts;
	TMap<FName, int32> SitesPerDistrict;
	int32 SjVfxActors = 0;
	int32 TotalSites = 0;
	for (TActorIterator<ANiagaraActor> It(Refs.World); It; ++It)
	{
		const ANiagaraActor* Na = *It;
		const UNiagaraComponent* Nc = Na ? Na->GetNiagaraComponent() : nullptr;
		const UNiagaraSystem* Sys = Nc ? Nc->GetAsset() : nullptr;
		if (!Sys || !Sys->GetName().StartsWith(TEXT("NS_SJ_")))
		{
			continue;
		}
		++SjVfxActors;
		const TArray<FVector> SiteLocs = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
		    const_cast<UNiagaraComponent*>(Nc), MurimNiagaraParams::SourceLocations);
		const int32 SitesHere = FMath::Max(1, SiteLocs.Num());
		TotalSites += SitesHere;
		auto RecordSite = [&Refs, &ActiveDistricts, &SitesPerDistrict](const FVector& Loc)
		{
			const EMurimDistrictId D = Refs.TW->GetDistrictModel().ResolveDistrictStateless(Loc.X, Loc.Y);
			const FName DName(Refs.TW->GetDistrictModel().GetDistrictDisplayName(D));
			ActiveDistricts.Add(DName);
			SitesPerDistrict.FindOrAdd(DName)++;
		};
		if (SiteLocs.Num() > 0)
		{
			for (const FVector& L : SiteLocs)
			{
				RecordSite(L);
			}
		}
		else
		{
			RecordSite(Na->GetActorLocation());
		}
	}
	Test.TestTrue(FString::Printf(TEXT("T-ENG-31 NS_SJ_* actor count <= 48 (got %d)"), SjVfxActors),
	              SjVfxActors > 0 && SjVfxActors <= 48);
	Test.TestTrue(FString::Printf(TEXT("T-ENG-31 Active NS_SJ_* sites >= 180 (got %d)"), TotalSites),
	              TotalSites >= 180);
	for (const TPair<FName, int32>& Pair : SitesPerDistrict)
	{
		Test.TestTrue(FString::Printf(TEXT("T-ENG-31 District %s has >= 2 simultaneous VFX sites (got %d)"),
		                              *Pair.Key.ToString(), Pair.Value),
		              Pair.Value >= 2);
	}
	Test.TestTrue(TEXT("T-ENG-31 Multiple active districts populated (>= 6)"), ActiveDistricts.Num() >= 6);

	// Inlined Look-Lock parity board and D1-D6 inspection poses (decoupled from archived playtest scripts per DEC-171).
	struct FParityCameraPoseT31
	{
		const TCHAR* SubjectId;
		double X;
		double Y;
		double Z;
		double Yaw;
		double Pitch;
		bool bParityBoard;
	};
	static constexpr FParityCameraPoseT31 ParityPoses[] = {
	    {TEXT("D4_Day_Street_ROI"), 7790.0, -5730.0, 870.0, -46.0649, 9.8991, true},
	    {TEXT("D1_Day_Wharf_ROI"), -19100.0, -1570.0, 340.0, 32.9362, -1.2751, true},
	    {TEXT("D5_Day_Courtyard_ROI"), 18840.0, -17270.0, 1845.0, -53.7283, 1.6612, true},
	    {TEXT("D2_Day_Bazaar_ROI"), -5190.0, 121.0, 444.0, 0.2761, -0.046, true},
	    {TEXT("D2_Day_Shopfront_ROI"), 473.0, 8873.0, 524.0, 107.8262, -3.4184, true},
	    {TEXT("D6_Day_Shrine_ROI"), -4700.0, 26360.0, 2580.0, -100.9738, 12.1248, true},
	    {TEXT("D4_Night_Street_ROI"), 7740.0, 320.0, 913.0, -90.2581, 1.0322, true},
	    {TEXT("D2_Rain_Quay_ROI"), 947.0, 7850.0, 509.0, 178.3045, -1.7512, true},
	    {TEXT("D2_SubZoneA_Day_ROI"), -4400.0, -1200.0, 455.0, -59.74, -1.45, false},
	    {TEXT("D2_SubZoneB_Day_ROI"), -2350.0, -12450.0, 560.0, 85.9144, 8.1097, false},
	    {TEXT("D2_SubZoneC_Day_ROI"), 4450.0, 1800.0, 635.0, 65.56, -0.47, false},
	    {TEXT("D2_SubZoneD_Day_ROI"), 3950.0, 9600.0, 560.0, 90.0, -0.98, false},
	    {TEXT("D2_SubZoneE_Day_ROI"), 800.0, 14650.0, 780.0, 0.0, -0.85, false},
	    {TEXT("D2_SubZoneA_Dusk_ROI"), -4100.0, 2100.0, 460.0, 71.56, -1.56, false},
	    {TEXT("D2_SubZoneB_Night_ROI"), -3900.0, -9350.0, 455.0, 180.0, 2.38, false},
	    {TEXT("D2_SubZoneE_Night_ROI"), 1150.0, 14650.0, 790.0, 0.0, -0.57, false},
	    {TEXT("D2_Protected_Bazaar_ROI"), -5050.0, 140.0, 450.0, 0.0, 0.0, false},
	    {TEXT("D2_Protected_Indigo_ROI"), -5500.0, 650.0, 445.0, -90.0, -0.55, false},
	    {TEXT("D5_SubZoneA_Day_ROI"), 16850.0, -26420.0, 1510.0, -27.6995, 2.1128, false},
	    {TEXT("D5_SubZoneB_Day_ROI"), 19550.0, -10450.0, 1945.0, 94.3208, 0.5078, false},
	    {TEXT("D5_SubZoneC_Day_ROI"), 19250.0, 1600.0, 2115.0, -94.7636, -2.3777, false},
	    {TEXT("BLD_D5_057"), 19100.0, 4450.0, 2160.0, 0.0, -1.273, false},
	    {TEXT("D5_SubZoneD_Day_ROI"), 18550.0, 14250.0, 2100.0, 155.7723, -13.256, false},
	    {TEXT("CONN_D5_011"), 18840.0, -17270.0, 1845.0, -53.7283, 1.6612, false},
	    {TEXT("CONN_D5_079"), 19200.0, 1550.0, 2115.0, -85.4261, -1.5988, false},
	    {TEXT("CONN_D5_083"), 19600.0, 14280.0, 2511.0, 3.8141, 1.0888, false},
	    {TEXT("D5_Protected_LowerWell_ROI"), 16420.0, -13800.0, 1600.0, 83.8171, -1.4238, false},
	    {TEXT("LNK_D5_WestRimLookoutStep"), 15350.0, -10400.0, 1640.0, 0.0, -0.9167, false},
	    {TEXT("LM_CanalWarehouse"), -1450.0, -5650.0, 740.0, -96.7098, 8.3094, false},
	    {TEXT("CONN_D1_085"), -14200.0, -26400.0, 390.0, 0.0, 0.0, false},
	    {TEXT("LM_BlackMarketDen"), -13450.0, 9100.0, 480.0, 40.3141, 2.6459, false},
	    {TEXT("CONN_D3_102"), -1350.0, -20600.0, 740.0, -90.0, 0.0, false},
	    {TEXT("LM_PortGuildhall"), 1800.0, -24200.0, 860.0, 90.0, 4.0856, false},
	    {TEXT("CONN_D4_109"), 7800.0, -2900.0, 900.0, 18.7413, -1.937, false},
	    {TEXT("LM_MartialHall"), 9450.0, 9200.0, 1120.0, 0.0, 5.7106, false},
	    {TEXT("CONN_D5_053"), 18760.0, 1440.0, 2118.0, 131.0353, -15.7573, false},
	    {TEXT("CONN_D6_123"), -12200.0, 20600.0, 2560.0, 40.9144, -0.2886, false},
	    {TEXT("BLD_D6_023"), 11000.0, 19600.0, 2740.0, 39.7188, -1.3558, false},
	    {TEXT("LNK_D4_MidTeahouseAlley"), 9200.0, 1450.0, 980.0, 0.0, 1.4321, false},
	    {TEXT("LM_BlackMarketDen"), -13450.0, 9100.0, 480.0, 40.3141, 2.6459, false},
	    {TEXT("LM_PortGuildhall"), 2600.0, -24200.0, 820.0, 105.9454, 3.1449, false},
	    {TEXT("BLD_D6_029"), 14200.0, 20400.0, 2760.0, 30.4655, 0.0, false},
	    {TEXT("BLD_D3_055"), -1350.0, -18200.0, 705.0, -90.0, -3.0, false},
	    {TEXT("BLD_D3_008"), -1350.0, -23800.0, 710.0, 90.0, -4.0, false},
	    {TEXT("BLD_D3_040_Door_01"), -960.0, -21420.0, 725.0, 0.0, -4.0, false},
	    {TEXT("BLD_D3_040"), -1180.0, -21415.0, 725.0, 0.0, -8.0, false},
	    {TEXT("BLD_D3_039"), -1520.0, -21400.0, 690.0, 180.0, -7.0, false},
	    {TEXT("CONN_D3_109"), -1580.0, -18800.0, 700.0, -135.0, -5.0, false},
	    {TEXT("LM_CustomsHouse"), -4171.0, -17200.0, 670.0, -90.0, -3.0, false},
	    {TEXT("CONN_D3_103"), 3100.0, -25100.0, 775.0, 0.0, -4.0, false},
	    {TEXT("LM_PortGuildhall"), 2200.0, -24500.0, 780.0, 98.0, -2.0, false},
	    {TEXT("BLD_D3_056"), 5400.0, -24400.0, 810.0, 90.0, -4.0, false},
	    {TEXT("CONN_D3_112"), 12800.0, -18600.0, 910.0, 25.0, -5.0, false}};

	int32 CheckedPoses = 0;
	int32 ParityBoardCount = 0;
	for (const FParityCameraPoseT31& Pose : ParityPoses)
	{
		if (Pose.bParityBoard)
		{
			++ParityBoardCount;
		}
		++CheckedPoses;
		const FVector Origin(Pose.X, Pose.Y, Pose.Z);
		const bool bSphereBlocked = Refs.World->OverlapBlockingTestByChannel(
		    Origin, FQuat::Identity, ECC_MurimGhostCamera, FCollisionShape::MakeSphere(28.0f));
		Test.TestFalse(FString::Printf(TEXT("T-ENG-31 PT-30 pose %s 28 cm sphere clear"), Pose.SubjectId),
		               bSphereBlocked);

		const FVector Fwd = FRotator(Pose.Pitch, Pose.Yaw, 0.0).Vector();
		FHitResult FwdHit;
		const bool bFwdBlocked = Refs.World->LineTraceSingleByChannel(FwdHit, Origin + Fwd * 30.0,
		                                                              Origin + Fwd * 300.0, ECC_MurimGhostCamera);
		Test.TestFalse(
		    FString::Printf(TEXT("T-ENG-31 PT-30 pose %s 300 cm forward trace unobstructed"), Pose.SubjectId),
		    bFwdBlocked);
	}
	Test.TestTrue(TEXT("T-ENG-31 Audited >= 16 PT-30 poses (8 parity + expanded D1-D6 views)"), CheckedPoses >= 16);
	Test.TestEqual(TEXT("T-ENG-31 Audited all 8 PT-30 Look-Lock parity boards"), ParityBoardCount, 8);
}
} // namespace

// T-ENG-31: Shuangjin urban fabric connectives, paving exclusion, corridor slopes/gaps, multi-site VFX, and PT-30
// Look-Lock raycast parity.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimShuangjinUrbanFabricMultiSiteVfxAndParityAuditT31Test,
                                 "MurimGame.Integration.T_ENG_31_ShuangjinUrbanFabricMultiSiteVfxAndParityAudit",
                                 GMurimIntegrationTestFlags)

bool FMurimShuangjinUrbanFabricMultiSiteVfxAndParityAuditT31Test::RunTest(const FString& Parameters)
{
	FMurimIntegrationRefs Refs;
	if (!Refs.Init(*this))
	{
		return false;
	}
	Refs.UI->GetTitleScreenWidget()->ClickStart();

	AuditConnectivesAndPavingExclusionT31(*this, Refs.World);
	AuditSplineSlopesAndCorridorGapsT31(*this, Refs.World);
	AuditD3CorridorGapsT31(*this);
	AuditD5DryLandVoidsT31(*this);
	AuditMultiSiteVfxAndPt30ParityRaycastsT31(*this, Refs);

	return !HasAnyErrors();
}
#endif
