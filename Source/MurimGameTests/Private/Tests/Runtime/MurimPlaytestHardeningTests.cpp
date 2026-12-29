#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Automation/MurimPlaytestTelemetry.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/LightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PointLight.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "NiagaraComponent.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Settings/MurimUserSettings.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UObject/Package.h"

namespace
{
constexpr EAutomationTestFlags GMurimHardeningTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FHardeningSession
{
	FMurimScopedTestWorld Scope{false, AMurimGameMode::StaticClass()};
	AMurimGameMode* Mode = nullptr;
	AMurimPlayerController* Controller = nullptr;
	UMurimTimeWeatherSubsystem* TimeWeather = nullptr;

	FHardeningSession()
	{
		if (!Scope.World)
		{
			return;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Controller = Scope.World->SpawnActor<AMurimPlayerController>(
		    AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		if (Controller)
		{
			Controller->SetAsLocalPlayerController();
		}
		Scope.World->InitializeActorsForPlay(FURL());
		Scope.World->BeginPlay();
		Mode = Scope.World->GetAuthGameMode<AMurimGameMode>();
		TimeWeather = Scope.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	}

	bool IsReady() const
	{
		return Scope.World && Mode && Controller && TimeWeather && Mode->GetGhostCamera();
	}
};

/**
 * The hero's default settings in a file of their own. The camera saves the shoulder on every swap, so without this a
 * test starts on the side that the last run left behind and leaves its own side to the next. Declare it before the
 * session, which reads the settings as it starts and may save them until it ends.
 */
struct FDefaultHeroSettings
{
	FMurimScopedSettingsAndCvarGuard Guard;
	const FString Ini = FPaths::Combine(
	    FPaths::ProjectSavedDir(), TEXT("Automation"),
	    FString::Printf(TEXT("HardeningHero_%s.ini"), *FGuid::NewGuid().ToString(EGuidFormats::Digits)));

	FDefaultHeroSettings()
	{
		UMurimUserSettings::SetPlaytestIniOverrideForTest(Ini);
		if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			Settings->SetHeroUserSettings(FMurimHeroUserSettings{});
		}
	}

	~FDefaultHeroSettings()
	{
		IFileManager::Get().Delete(*Ini, false, true);
	}

	FDefaultHeroSettings(const FDefaultHeroSettings&) = delete;
	FDefaultHeroSettings& operator=(const FDefaultHeroSettings&) = delete;
};

bool ParseJsonObjectString(const FString& RawJson, TSharedPtr<FJsonObject>& OutObj)
{
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(RawJson);
	return FJsonSerializer::Deserialize(Reader, OutObj) && OutObj.IsValid();
}

bool RunHardeningScript(FAutomationTestBase& Test, const FHardeningSession& Session, const FString& ScriptBody,
                        int32 MaxTicks = 400)
{
	const UGameInstance* GI = Session.Scope.World ? Session.Scope.World->GetGameInstance() : nullptr;
	UMurimPlaytestHookSubsystem* Hooks = GI ? GI->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	if (!Test.TestNotNull(TEXT("PlaytestHookSubsystem exists"), Hooks))
	{
		return false;
	}
	const FString ScriptPath =
	    FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                    FString::Printf(TEXT("Hardening_%s.json"), *FGuid::NewGuid().ToString(EGuidFormats::Digits)));
	if (!Test.TestTrue(TEXT("Saved temporary script JSON"), FFileHelper::SaveStringToFile(ScriptBody, *ScriptPath)))
	{
		return false;
	}
	const bool bLoaded = Hooks->LoadPlaytestScriptFromFile(ScriptPath);
	IFileManager::Get().Delete(*ScriptPath);
	if (!bLoaded)
	{
		return false;
	}

	constexpr float Dt = 1.0f / 60.0f;
	for (int32 Frame = 0; Frame < MaxTicks && Hooks->IsScriptRunning(); ++Frame)
	{
		Hooks->Tick(Dt);
		Session.Controller->PlayerTick(Dt);
		++GFrameCounter;
		Session.Scope.World->Tick(LEVELTICK_All, Dt);
	}
	return !Hooks->IsScriptRunning() && Hooks->DidScriptPass();
}

struct FHardeningTempViewport
{
	UGameViewportClient* Prev = nullptr;
	UGameViewportClient* Temp = nullptr;
	bool bInstalled = false;

	FHardeningTempViewport()
	{
		if (GEngine && !GEngine->GameViewport)
		{
			Prev = GEngine->GameViewport;
			Temp = NewObject<UGameViewportClient>(GEngine);
			if (Temp)
			{
				Temp->AddToRoot();
				GEngine->GameViewport = Temp;
				bInstalled = true;
			}
		}
	}

	~FHardeningTempViewport()
	{
		if (bInstalled && GEngine)
		{
			GEngine->GameViewport = Prev;
		}
		if (Temp)
		{
			Temp->RemoveFromRoot();
			Temp = nullptr;
		}
	}

	UGameViewportClient* Get() const
	{
		return GEngine ? GEngine->GameViewport.Get() : nullptr;
	}
};

void SpawnHeroGroundSlab(UWorld& World)
{
	const FMurimVec3 StartFeet = FMurimHeroMovementConfig{}.StartFeetCm;
	AActor* Ground = World.SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Ground);
	Slab->SetBoxExtent(FVector(4000.0, 4000.0, 50.0));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Ground->SetRootComponent(Slab);
	Slab->RegisterComponent();
	Ground->SetActorLocation(FVector(StartFeet.X, StartFeet.Y, StartFeet.Z - 50.0));
}

void VerifySidecarRootFields(FAutomationTestBase& Test, const FJsonObject& Meta, const TCHAR* ExpectedSession,
                             bool bExpectedHudHidden, int32 ExpectedMissingMats)
{
	Test.TestEqual(TEXT("Sidecar sessionState"), Meta.GetStringField(TEXT("sessionState")), FString(ExpectedSession));
	Test.TestEqual(TEXT("Sidecar playMode"), Meta.GetStringField(TEXT("playMode")), FString(TEXT("Hero")));
	Test.TestEqual(TEXT("Sidecar hudHidden"), Meta.GetBoolField(TEXT("hudHidden")), bExpectedHudHidden);
	Test.TestEqual(TEXT("Sidecar missingMaterialCount"),
	               static_cast<int32>(Meta.GetNumberField(TEXT("missingMaterialCount"))), ExpectedMissingMats);
	Test.TestFalse(TEXT("Sidecar naniteAsyncBusy false in NullRHI"), Meta.GetBoolField(TEXT("naniteAsyncBusy")));
	Test.TestEqual(TEXT("Sidecar wantingTextures 0 in NullRHI"),
	               static_cast<int32>(Meta.GetNumberField(TEXT("wantingTextures"))), 0);
}

void VerifySidecarHeroPoseFields(FAutomationTestBase& Test, const FJsonObject& Actor, bool bExpectedLeftShoulder)
{
	Test.TestEqual(TEXT("actorPose.kind"), Actor.GetStringField(TEXT("kind")), FString(TEXT("hero")));
	Test.TestTrue(TEXT("actorPose.gait string"), Actor.HasTypedField<EJson::String>(TEXT("gait")));
	Test.TestTrue(TEXT("actorPose.phase string"), Actor.HasTypedField<EJson::String>(TEXT("phase")));
	Test.TestFalse(TEXT("actorPose.onStairs false on flat slab"), Actor.GetBoolField(TEXT("onStairs")));
	Test.TestTrue(TEXT("actorPose.walkToggled bool"), Actor.HasTypedField<EJson::Boolean>(TEXT("walkToggled")));
	Test.TestEqual(TEXT("actorPose.stuckEvents 0"), static_cast<int32>(Actor.GetNumberField(TEXT("stuckEvents"))), 0);
	Test.TestTrue(TEXT("actorPose.totalTravelCm number"), Actor.HasTypedField<EJson::Number>(TEXT("totalTravelCm")));
	Test.TestTrue(TEXT("actorPose.doorTargetId string"), Actor.HasTypedField<EJson::String>(TEXT("doorTargetId")));
	Test.TestTrue(TEXT("actorPose.cameraWantedDistanceCm > 0"),
	              Actor.GetNumberField(TEXT("cameraWantedDistanceCm")) > 0.0);
	Test.TestTrue(TEXT("actorPose.cameraPulledIn bool"), Actor.HasTypedField<EJson::Boolean>(TEXT("cameraPulledIn")));
	Test.TestTrue(TEXT("actorPose.heroOpacity > 0"), Actor.GetNumberField(TEXT("heroOpacity")) > 0.0);
	Test.TestEqual(TEXT("actorPose.leftShoulder"), Actor.GetBoolField(TEXT("leftShoulder")), bExpectedLeftShoulder);
	const double SideOffset = Actor.GetNumberField(TEXT("shoulderSideOffsetCm"));
	Test.TestEqual(TEXT("actorPose.shoulderSideOffsetCm sign matches shoulder"), SideOffset < 0.0,
	               bExpectedLeftShoulder);
}

bool TelemetryAssertionsContain(const UMurimPlaytestHookSubsystem& Hooks, const TCHAR* Substring)
{
	return Hooks.BuildSanitizedTelemetryJson(TEXT("HARDEN-SHOT")).Contains(Substring);
}

int32 CountWorldStaticMeshActors(UWorld& World)
{
	int32 Count = 0;
	for (TActorIterator<AStaticMeshActor> It(&World); It; ++It)
	{
		++Count;
	}
	return Count;
}
} // namespace

// Wall-clock hitch (>33ms), uncapped frame count (>4096), anchor reset, reservoir percentiles, and memory growth math.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWallClockHitchAndMemoryTest,
                                 "MurimGame.Runtime.PlaytestHardening.WallClockHitchAndMemoryMath",
                                 GMurimHardeningTestFlags)

bool FMurimWallClockHitchAndMemoryTest::RunTest(const FString& Parameters)
{
	FMurimWallPerfAccum Accum;
	Accum.Reset();

	double ClockSec = 100.0;
	Accum.RecordWallTick(ClockSec); // Initial anchor frame only
	TestEqual(TEXT("Initial anchor tick does not add a frame interval"), Accum.WallFrameCount, 0);

	constexpr int32 NormalFrames = 4990;
	constexpr int32 HitchFrames = 10;
	for (int32 Idx = 0; Idx < NormalFrames; ++Idx)
	{
		ClockSec += 0.010; // 10.0 ms
		Accum.RecordWallTick(ClockSec);
	}
	// Intentional screenshot/wait stall of 500ms must NOT count as a hitch when anchor resets.
	Accum.ResetWallAnchor();
	ClockSec += 0.500;
	Accum.RecordWallTick(ClockSec); // Re-anchor cleanly
	for (int32 Idx = 0; Idx < HitchFrames; ++Idx)
	{
		ClockSec += 0.040; // 40.0 ms (> 33ms hitch threshold)
		Accum.RecordWallTick(ClockSec);
	}

	TestTrue(TEXT("ShouldSampleMemory is true before baseline"), Accum.ShouldSampleMemory(100.0));
	double MemClockSec = 100.0;
	for (int32 SampleIdx = 0; SampleIdx < 140; ++SampleIdx)
	{
		UMurimPlaytestHookSubsystem::FMurimMemorySample Sample;
		Sample.UsedPhysicalMiB = (SampleIdx == 0) ? 1000.0 : ((SampleIdx == 50) ? 1200.0 : 1040.0);
		Sample.PeakUsedPhysicalMiB = 1250.0;
		Sample.UsedVirtualMiB = 2000.0;
		Sample.AssetVramMiB = (SampleIdx == 0) ? 500.0 : 525.0;
		Sample.RenderTargetMiB = 128.0;
		Accum.RecordMemorySample(MemClockSec, Sample);
		if (SampleIdx == 0)
		{
			TestFalse(TEXT("ShouldSampleMemory false before 5s interval"), Accum.ShouldSampleMemory(MemClockSec + 2.5));
			TestTrue(TEXT("ShouldSampleMemory true at 5s interval"), Accum.ShouldSampleMemory(MemClockSec + 5.0));
		}
		MemClockSec += 5.0;
	}

	const FMurimWallPerfSummary Summary = Accum.BuildSummary();
	TestEqual(TEXT("Total wall frame count exceeds 4096 without capping"), Summary.WallFrameCount,
	          NormalFrames + HitchFrames);
	TestEqual(TEXT("Exact hitch count excludes intentional anchor-reset stall"), Summary.HitchCount33ms, HitchFrames);
	TestTrue(TEXT("Peak wall frame ms is 40ms, not 500ms stall"), FMath::IsNearlyEqual(Summary.PeakWallFrameMs, 40.0, 0.05));
	TestTrue(TEXT("Wall duration matches exact streaming sum (50.3s)"),
	         FMath::IsNearlyEqual(Summary.WallDurationSec, 50.3, 0.05));
	TestTrue(TEXT("Mean wall frame ms matches exact streaming average"),
	         FMath::IsNearlyEqual(Summary.MeanWallFrameMs, 50300.0 / 5000.0, 0.05));
	TestTrue(TEXT("Hitches per minute computed from wall duration"),
	         FMath::IsNearlyEqual(Summary.HitchesPerMinute, (10.0 / 50.3) * 60.0, 0.1));
	TestTrue(TEXT("Percentiles are monotonically ordered"),
	         Summary.P50WallFrameMs <= Summary.P95WallFrameMs && Summary.P95WallFrameMs <= Summary.P99WallFrameMs &&
	             Summary.P99WallFrameMs <= Summary.PeakWallFrameMs);

	TestEqual(TEXT("Memory sample array is bounded at MaxMemorySamples (128)"), Summary.MemorySamples.Num(),
	          FMurimWallPerfAccum::MaxMemorySamples);
	TestTrue(TEXT("Memory baseline preserved"), FMath::IsNearlyEqual(Summary.MemoryBaselineMiB, 1000.0, 1e-3));
	TestTrue(TEXT("Memory end preserved"), FMath::IsNearlyEqual(Summary.MemoryEndMiB, 1040.0, 1e-3));
	TestTrue(TEXT("Memory peak preserved"), FMath::IsNearlyEqual(Summary.MemoryPeakMiB, 1200.0, 1e-3));
	TestTrue(TEXT("Memory net growth pct is +4.0%"), FMath::IsNearlyEqual(Summary.MemoryNetGrowthPct, 4.0, 1e-3));
	TestTrue(TEXT("VRAM net growth pct is +5.0%"), FMath::IsNearlyEqual(Summary.VramNetGrowthPct, 5.0, 1e-3));
	TestTrue(TEXT("First memory sample retains baseline"),
	         FMath::IsNearlyEqual(Summary.MemorySamples[0].UsedPhysicalMiB, 1000.0, 1e-3));
	TestTrue(TEXT("Last memory sample retains final reading"),
	         FMath::IsNearlyEqual(Summary.MemorySamples.Last().UsedPhysicalMiB, 1040.0, 1e-3));

	TSharedRef<FJsonObject> JsonObj = MakeShared<FJsonObject>();
	MurimPlaytestTelemetry::AppendWallPerfSummaryToJson(*JsonObj, Summary);
	TestTrue(TEXT("JSON has wallFrameCount"), JsonObj->HasField(TEXT("wallFrameCount")));
	TestTrue(TEXT("JSON has hitchCount33ms"), JsonObj->HasField(TEXT("hitchCount33ms")));
	TestTrue(TEXT("JSON has memoryNetGrowthPct"), JsonObj->HasField(TEXT("memoryNetGrowthPct")));
	TestTrue(TEXT("JSON has memorySamples"), JsonObj->HasField(TEXT("memorySamples")));
	return !HasAnyErrors();
}

// Live stuck-player watchdog: healthy travel, discrete 3s stuck windows, anchor resets, and modal/idle clearing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWatchdogMathTest,
                                 "MurimGame.Runtime.PlaytestHardening.HeroStuckWatchdogMath",
                                 GMurimHardeningTestFlags)

bool FMurimHeroWatchdogMathTest::RunTest(const FString& Parameters)
{
	FMurimHeroWatchdog Watchdog;
	Watchdog.Reset();

	// Moving smoothly at 50 cm/s while input held must never trigger stuck events.
	Watchdog.SetMoveInputHeld(true);
	double T = 10.0;
	FVector Pos(0.0, 0.0, 200.0);
	for (int32 Step = 0; Step <= 50; ++Step)
	{
		const bool bStuck = Watchdog.Update(T, true, Pos);
		TestFalse(TEXT("Progressing hero is not stuck"), bStuck);
		T += 0.1;
		Pos.X += 5.0;
	}
	TestEqual(TEXT("Zero stuck events while progressing"), Watchdog.StuckEventCount, 0);
	TestTrue(TEXT("Total travel tracks 2D distance (~250 cm)"), FMath::IsNearlyEqual(Watchdog.TotalTravelCm, 250.0, 1.0));

	// Blocked hero moving < 15 cm across 3.0s triggers discrete stuck windows.
	const FVector StuckPos = Pos;
	TestFalse(TEXT("Anchor established at stall start"), Watchdog.Update(T, true, StuckPos));
	TestFalse(TEXT("Not stuck at 2.9s"), Watchdog.Update(T + 2.9, true, StuckPos + FVector(10.0, 0.0, 0.0)));
	TestTrue(TEXT("First stuck window triggers at >= 3.0s"),
	         Watchdog.Update(T + 3.05, true, StuckPos + FVector(12.0, 0.0, 0.0)));
	TestEqual(TEXT("Stuck count incremented to 1"), Watchdog.StuckEventCount, 1);

	// Anchor advanced, so +1.5s is not a second event yet; +3.1s triggers the second discrete event.
	TestFalse(TEXT("No duplicate event within next 3s window"),
	          Watchdog.Update(T + 4.55, true, StuckPos + FVector(12.0, 0.0, 0.0)));
	TestTrue(TEXT("Second discrete stuck event after another 3s"),
	         Watchdog.Update(T + 6.10, true, StuckPos + FVector(12.0, 0.0, 0.0)));
	TestEqual(TEXT("Stuck count incremented to 2"), Watchdog.StuckEventCount, 2);

	// ResetAnchor (e.g. screenshot pause) prevents false trigger; leaving LiveCity clears held input.
	Watchdog.ResetAnchor();
	TestFalse(TEXT("Re-anchored after ResetAnchor"), Watchdog.Update(T + 20.0, true, StuckPos));
	TestFalse(TEXT("Leaving LiveCity clears move input"), Watchdog.Update(T + 20.1, false, StuckPos));
	TestFalse(TEXT("Move input stays cleared when returning to LiveCity"), Watchdog.bMoveInputHeld);
	TestFalse(TEXT("Standing idle for 10s without input never triggers stuck"), Watchdog.Update(T + 35.0, true, StuckPos));
	TestEqual(TEXT("Stuck count remains 2"), Watchdog.StuckEventCount, 2);
	return !HasAnyErrors();
}

// Offscreen OS focus loss isolation vs explicit SimulateApplicationFocusChanged + cursor-warp suppression predicate.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimOffscreenFocusIsolationTest,
                                 "MurimGame.Runtime.PlaytestHardening.OffscreenFocusIsolation",
                                 GMurimHardeningTestFlags)

bool FMurimOffscreenFocusIsolationTest::RunTest(const FString& Parameters)
{
	TestFalse(TEXT("Cursor warp allowed only when interactive non-offscreen without flag"),
	          MurimPlaytestTelemetry::ShouldSuppressCursorWarp(false, false, false));
	TestTrue(TEXT("Cursor warp suppressed when script running"),
	         MurimPlaytestTelemetry::ShouldSuppressCursorWarp(true, false, false));
	TestTrue(TEXT("Cursor warp suppressed when rendering offscreen"),
	         MurimPlaytestTelemetry::ShouldSuppressCursorWarp(false, true, false));
	TestTrue(TEXT("Cursor warp suppressed when -MurimNoCursorWarp is set"),
	         MurimPlaytestTelemetry::ShouldSuppressCursorWarp(false, false, true));

	TestTrue(TEXT("OS focus loss ignored when rendering offscreen"),
	         AMurimPlayerController::ShouldIgnoreOsApplicationActivationChange(false, true));
	TestFalse(TEXT("OS focus loss honored when rendering onscreen"),
	          AMurimPlayerController::ShouldIgnoreOsApplicationActivationChange(false, false));
	TestFalse(TEXT("OS focus gain always honored"),
	          AMurimPlayerController::ShouldIgnoreOsApplicationActivationChange(true, true));

	FHardeningSession Session;
	if (!TestTrue(TEXT("Session ready"), Session.IsReady()))
	{
		return false;
	}
	Session.Mode->StartNewSession();
	TestEqual(TEXT("Started in LiveCity"), static_cast<uint8>(Session.Mode->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));

	// Offscreen OS focus loss must NOT pause game or drop bWindowFocused.
	Session.Controller->SimulateOsApplicationFocusChangedForTest(false, /*bRenderingOffScreen=*/true);
	TestTrue(TEXT("Offscreen OS focus loss keeps window focused"), Session.Controller->IsWindowFocused());
	TestEqual(TEXT("Offscreen OS focus loss keeps LiveCity active"),
	          static_cast<uint8>(Session.Mode->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::LiveCity));
	TestFalse(TEXT("Offscreen OS focus loss does not pause simulation"), Session.TimeWeather->IsPaused());

	// Onscreen OS focus loss still pauses as normal.
	Session.Controller->SimulateOsApplicationFocusChangedForTest(false, /*bRenderingOffScreen=*/false);
	TestFalse(TEXT("Onscreen OS focus loss clears bWindowFocused"), Session.Controller->IsWindowFocused());
	TestEqual(TEXT("Onscreen OS focus loss opens PauseMenu"), static_cast<uint8>(Session.Mode->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));

	// Restore, then verify explicit SimulateApplicationFocusChanged still works directly (T-ENG-03/04/10 parity).
	Session.Controller->SimulateApplicationFocusChanged(true);
	Session.Mode->ClosePauseMenu();
	TestTrue(TEXT("Restored LiveCity"), Session.Mode->GetSessionState() == EMurimGameSessionState::LiveCity);

	Session.Controller->SimulateApplicationFocusChanged(false);
	TestFalse(TEXT("SimulateApplicationFocusChanged(false) clears focus"), Session.Controller->IsWindowFocused());
	TestEqual(TEXT("SimulateApplicationFocusChanged(false) opens PauseMenu"),
	          static_cast<uint8>(Session.Mode->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	return !HasAnyErrors();
}

// Material audit helper: detects nullptr/DefaultMaterial/WorldGridMaterial, ignores hidden actors, sanitizes names.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMaterialAuditHelperTest,
                                 "MurimGame.Runtime.PlaytestHardening.MaterialAuditHelper",
                                 GMurimHardeningTestFlags)

bool FMurimMaterialAuditHelperTest::RunTest(const FString& Parameters)
{
	const UMaterialInterface* DefaultMat = GEngine ? UMaterial::GetDefaultMaterial(MD_Surface) : nullptr;
	FString MatName;
	TestTrue(TEXT("nullptr flagged as missing material"),
	         MurimPlaytestTelemetry::IsMissingOrDefaultMaterial(nullptr, DefaultMat, MatName));
	TestEqual(TEXT("nullptr reports 'nullptr'"), MatName, FString(TEXT("nullptr")));

	if (DefaultMat)
	{
		TestTrue(TEXT("DefaultSurfaceMaterial flagged as missing"),
		         MurimPlaytestTelemetry::IsMissingOrDefaultMaterial(DefaultMat, DefaultMat, MatName));
	}

	UMaterial* GridMat = NewObject<UMaterial>(GetTransientPackage(), TEXT("WorldGridMaterial_TestDummy"));
	UMaterial* ValidMat = NewObject<UMaterial>(GetTransientPackage(), TEXT("M_MurimValidSurface_TestDummy"));
	TestTrue(TEXT("WorldGridMaterial name flagged as missing"),
	         MurimPlaytestTelemetry::IsMissingOrDefaultMaterial(GridMat, DefaultMat, MatName));
	TestFalse(TEXT("Valid custom material passes"),
	          MurimPlaytestTelemetry::IsMissingOrDefaultMaterial(ValidMat, DefaultMat, MatName));

	const FString Sanitized =
	    MurimPlaytestTelemetry::FormatSanitizedMaterialFinding(TEXT("Actor:A/B"), TEXT("Mesh\\Comp"), 2, TEXT("Grid"));
	TestFalse(TEXT("Sanitized entry contains no slashes or colons"),
	          Sanitized.Contains(TEXT("/")) || Sanitized.Contains(TEXT("\\")) || Sanitized.Contains(TEXT(":")));
	TestTrue(TEXT("Sanitized entry preserves slot format"), Sanitized.EndsWith(TEXT("[2]=Grid")));

	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!TestNotNull(TEXT("World valid"), World) || !TestNotNull(TEXT("Engine Cube loaded"), Cube))
	{
		return false;
	}

	AStaticMeshActor* VisibleMesh = World->SpawnActor<AStaticMeshActor>();
	if (!TestNotNull(TEXT("Spawned visible StaticMeshActor"), VisibleMesh))
	{
		return false;
	}
	UStaticMeshComponent* MeshComp = VisibleMesh->GetStaticMeshComponent();
	MeshComp->SetStaticMesh(Cube);
	MeshComp->SetMaterial(0, GridMat);

	AStaticMeshActor* HiddenMesh = World->SpawnActor<AStaticMeshActor>();
	if (HiddenMesh)
	{
		HiddenMesh->GetStaticMeshComponent()->SetStaticMesh(Cube);
		HiddenMesh->GetStaticMeshComponent()->SetMaterial(0, GridMat);
		HiddenMesh->SetActorHiddenInGame(true);
	}

	const FMurimMaterialAuditResult BadAudit = MurimPlaytestTelemetry::AuditWorldMaterials(*World);
	TestEqual(TEXT("Audit counts only visible broken mesh"), BadAudit.MissingCount, 1);
	TestEqual(TEXT("Audit records 1 missing entry"), BadAudit.MissingEntries.Num(), 1);

	MeshComp->SetMaterial(0, ValidMat);
	const FMurimMaterialAuditResult CleanAudit = MurimPlaytestTelemetry::AuditWorldMaterials(*World);
	TestEqual(TEXT("Valid material clears missing count"), CleanAudit.MissingCount, 0);
	TestEqual(TEXT("Hidden broken mesh ignored"), CleanAudit.MissingEntries.Num(), 0);
	return !HasAnyErrors();
}

// End-to-end JSON opcodes & header flags (deterministic, enforceEpicPreset, assert_hero, assert_session_state, etc.).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimPlaytestHardeningOpcodesTest,
                                 "MurimGame.Runtime.PlaytestHardening.OpcodesAndHeaderFlags",
                                 GMurimHardeningTestFlags)

bool FMurimPlaytestHardeningOpcodesTest::RunTest(const FString& Parameters)
{
	const FDefaultHeroSettings HeroSettings;
	FHardeningSession Session;
	if (!TestTrue(TEXT("Session ready"), Session.IsReady()))
	{
		return false;
	}
	const UGameInstance* GI = Session.Scope.World->GetGameInstance();
	UMurimPlaytestHookSubsystem* Hooks = GI ? GI->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("PlaytestHookSubsystem exists"), Hooks))
	{
		return false;
	}

	// Ground slab at Hua Yan's configured start feet so she can stand, walk, and jump cleanly.
	const FMurimVec3 StartFeet = FMurimHeroMovementConfig{}.StartFeetCm;
	AActor* Ground = Session.Scope.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Ground);
	Slab->SetBoxExtent(FVector(4000.0, 4000.0, 50.0));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Ground->SetRootComponent(Slab);
	Slab->RegisterComponent();
	Ground->SetActorLocation(FVector(StartFeet.X, StartFeet.Y, StartFeet.Z - 50.0));

	// 1) Header flag combinations: deterministic & enforceEpicPreset.
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const FMurimDisplayGraphicsSettings SavedSettings =
	    Settings ? Settings->GetDisplayGraphicsSettings() : FMurimDisplayGraphicsSettings{};
	const FString TempSettingsIni = FPaths::ProjectSavedDir() / TEXT("Automation/HardeningHeaderTest.ini");
	if (Settings)
	{
		FMurimDisplayGraphicsSettings LowSettings = SavedSettings;
		LowSettings.GraphicsQualityPreset = EMurimGraphicsQualityPreset::Low;
		Settings->ApplyDisplayAndGraphicsSettings(LowSettings, TempSettingsIni);
	}
	const FString SweepHeaderScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"HARDEN-HDR\",\"kind\":\"Capture\",\"deterministic\":true,"
	         "\"enforceEpicPreset\":false,\"steps\":[{\"op\":\"assert_session_state\",\"target\":\"TitleScreen\"}]}");
	TestTrue(TEXT("Capture script with enforceEpicPreset=false succeeds"),
	         RunHardeningScript(*this, Session, SweepHeaderScript));
	TestTrue(TEXT("Deterministic capture enabled"), Hooks->IsDeterministicCaptureEnabled());
	TestFalse(TEXT("enforceEpicPreset=false respected"), Hooks->ShouldEnforceEpicPreset());
	if (Settings)
	{
		TestEqual(TEXT("Low preset was NOT silently overridden to Epic"),
		          static_cast<uint8>(Settings->GetGraphicsQualityPreset()),
		          static_cast<uint8>(EMurimGraphicsQualityPreset::Low));
	}

	const FString LegacyCaptureScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"HARDEN-LEG\",\"kind\":\"Capture\","
	         "\"steps\":[{\"op\":\"assert_session_state\",\"target\":\"TitleScreen\"}]}");
	TestTrue(TEXT("Legacy Capture script defaults enforceEpicPreset=true"),
	         RunHardeningScript(*this, Session, LegacyCaptureScript));
	TestTrue(TEXT("Legacy Capture enables determinism"), Hooks->IsDeterministicCaptureEnabled());
	TestTrue(TEXT("Legacy Capture enforces Epic preset by default"), Hooks->ShouldEnforceEpicPreset());
	if (Settings)
	{
		Settings->ApplyDisplayAndGraphicsSettings(SavedSettings);
	}
	IFileManager::Get().Delete(*TempSettingsIni);

	// 2) Full critical-path opcodes + telemetry + material audit artifact.
	Session.Mode->StartNewSession();
	Session.Mode->SetPlayMode(EMurimPlayMode::Hero);
	AMurimHeroCharacter* Hero = Session.Mode->GetHero();
	if (TestNotNull(TEXT("Hero spawned"), Hero) && Hero->GetMesh() && !Hero->GetMesh()->GetSkeletalMeshAsset())
	{
		Hero->GetMesh()->SetSkeletalMeshAsset(NewObject<USkeletalMesh>(Hero, TEXT("SK_HardeningTestStub")));
	}
	Session.Mode->ReturnToTitle();

	const FString TelFilename =
	    FString::Printf(TEXT("harden_tel_%s.json"), *FGuid::NewGuid().ToString(EGuidFormats::Digits));
	const FString MatFilename =
	    FString::Printf(TEXT("harden_mat_%s.json"), *FGuid::NewGuid().ToString(EGuidFormats::Digits));
	const FString FullScript = FString::Printf(
	    TEXT("{\"schemaVersion\":1,\"id\":\"HARDEN-PATH\",\"kind\":\"Assert\",\"deterministic\":true,\"steps\":["
	         "{\"op\":\"assert_session_state\",\"target\":\"TitleScreen\"},"
	         "{\"op\":\"start_session\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"LiveCity\"},"
	         "{\"op\":\"set_play_mode\",\"target\":\"hero\"},"
	         "{\"op\":\"reset_soak_baseline\"},"
	         "{\"op\":\"perf_window_begin\",\"target\":\"critical_path\"},"
	         "{\"op\":\"assert_hero\",\"output\":\"checkpoint\"},"
	         "{\"op\":\"hero_shoulder_swap\"},"
	         "{\"op\":\"inject_key\",\"forward\":1},"
	         "{\"op\":\"wait_seconds\",\"durationSec\":0.6},"
	         "{\"op\":\"inject_key\",\"forward\":0,\"right\":0},"
	         "{\"op\":\"assert_hero\",\"minValue\":40.0,\"speed\":0,\"requireGrounded\":true},"
	         "{\"op\":\"hero_jump\"},"
	         "{\"op\":\"wait_frames\",\"frames\":3},"
	         "{\"op\":\"assert_hero\",\"requireGrounded\":false},"
	         "{\"op\":\"open_pass_time\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"PassTimeModal\"},"
	         "{\"op\":\"close_pass_time\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"LiveCity\"},"
	         "{\"op\":\"open_pause_menu\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"PauseMenu\"},"
	         "{\"op\":\"open_settings_modal\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"SettingsModal\"},"
	         "{\"op\":\"close_settings_modal\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"PauseMenu\"},"
	         "{\"op\":\"close_pause_menu\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"LiveCity\"},"
	         "{\"op\":\"audit_materials\",\"flag\":true,\"output\":\"%s\"},"
	         "{\"op\":\"perf_window_end\"},"
	         "{\"op\":\"sample_telemetry\",\"target\":\"HARDEN-PATH\",\"output\":\"%s\"},"
	         "{\"op\":\"return_to_title\"},"
	         "{\"op\":\"assert_session_state\",\"target\":\"TitleScreen\"}"
	         "]}"),
	    *MatFilename, *TelFilename);

	TestTrue(TEXT("Full hardened opcode script passes"), RunHardeningScript(*this, Session, FullScript, 600));
	TestEqual(TEXT("Zero stuck events during critical path"), Hooks->GetHeroStuckEventCount(), 0);
	TestEqual(TEXT("Zero missing materials reported"), Hooks->GetLastMissingMaterialCount(), 0);

	// 3) Verify emitted JSON telemetry & material audit schemas.
	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PlaytestCaptures"));
	const FString TelPath = FPaths::Combine(OutDir, TelFilename);
	const FString MatPath = FPaths::Combine(OutDir, MatFilename);
	FString TelRaw;
	FString MatRaw;
	TSharedPtr<FJsonObject> TelJson;
	TSharedPtr<FJsonObject> MatJson;
	if (TestTrue(TEXT("Telemetry JSON file written"), FFileHelper::LoadFileToString(TelRaw, *TelPath)) &&
	    TestTrue(TEXT("Telemetry JSON valid"), ParseJsonObjectString(TelRaw, TelJson)))
	{
		for (const TCHAR* Key : {TEXT("wallFrameCount"), TEXT("wallDurationSec"), TEXT("meanWallFrameMs"),
		                         TEXT("p50WallFrameMs"), TEXT("p95WallFrameMs"), TEXT("p99WallFrameMs"),
		                         TEXT("peakWallFrameMs"), TEXT("hitchCount33ms"), TEXT("hitchesPerMinute"),
		                         TEXT("memoryBaselineMiB"), TEXT("memoryEndMiB"), TEXT("memoryPeakMiB"),
		                         TEXT("memoryNetGrowthPct"), TEXT("vramBaselineMiB"), TEXT("vramEndMiB"),
		                         TEXT("vramNetGrowthPct"), TEXT("memorySamples"), TEXT("sessionState"),
		                         TEXT("playMode"), TEXT("stuckEventCount"), TEXT("hero"), TEXT("missingMaterialCount"),
		                         TEXT("missingMaterials"), TEXT("assertions")})
		{
			TestTrue(FString::Printf(TEXT("Telemetry JSON contains %s"), Key), TelJson->HasField(Key));
		}
		const TSharedPtr<FJsonObject>* HeroObj = nullptr;
		if (TestTrue(TEXT("Telemetry hero is an object"), TelJson->TryGetObjectField(TEXT("hero"), HeroObj) && HeroObj))
		{
			TestTrue(TEXT("hero.active"), (*HeroObj)->GetBoolField(TEXT("active")));
			TestTrue(TEXT("hero.hasBody"), (*HeroObj)->GetBoolField(TEXT("hasBody")));
			TestTrue(TEXT("hero.totalTravelCm > 40"), (*HeroObj)->GetNumberField(TEXT("totalTravelCm")) > 40.0);
		}
		const TArray<TSharedPtr<FJsonValue>>* WinArr = nullptr;
		if (TestTrue(TEXT("Telemetry windows array present"),
		             TelJson->TryGetArrayField(TEXT("windows"), WinArr) && WinArr && WinArr->Num() == 1))
		{
			const TSharedPtr<FJsonObject>* WinObj = nullptr;
			if (TestTrue(TEXT("Window 0 is object"), (*WinArr)[0]->TryGetObject(WinObj) && WinObj))
			{
				TestTrue(TEXT("Window 0 has wallFrameCount"), (*WinObj)->HasField(TEXT("wallFrameCount")));
				TestTrue(TEXT("Window 0 has memorySamples"), (*WinObj)->HasField(TEXT("memorySamples")));
				TestTrue(TEXT("Window 0 recorded wall frames"), (*WinObj)->GetNumberField(TEXT("wallFrameCount")) > 0);
			}
		}
	}
	if (TestTrue(TEXT("Material audit JSON written"), FFileHelper::LoadFileToString(MatRaw, *MatPath)) &&
	    TestTrue(TEXT("Material audit JSON valid"), ParseJsonObjectString(MatRaw, MatJson)))
	{
		TestEqual(TEXT("Material audit JSON missingMaterialCount == 0"),
		          static_cast<int32>(MatJson->GetNumberField(TEXT("missingMaterialCount"))), 0);
	}
	IFileManager::Get().Delete(*TelPath);
	IFileManager::Get().Delete(*MatPath);

	// 4) Negative assertion check: mismatched session state fails the script cleanly.
	const FString BadStateScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"HARDEN-NEG\",\"kind\":\"Assert\","
	         "\"steps\":[{\"op\":\"assert_session_state\",\"target\":\"PauseMenu\"}]}");
	TestFalse(TEXT("Mismatched assert_session_state fails script"), RunHardeningScript(*this, Session, BadStateScript));
	return !HasAnyErrors();
}

// Additive capture sidecar telemetry: root session/streaming/material fields and 12 hero actorPose fields.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimCaptureSidecarTelemetryTest,
                                 "MurimGame.Runtime.PlaytestHardening.CaptureSidecarTelemetry",
                                 GMurimHardeningTestFlags)

bool FMurimCaptureSidecarTelemetryTest::RunTest(const FString& Parameters)
{
	const FDefaultHeroSettings HeroSettings;
	FHardeningSession Session;
	if (!TestTrue(TEXT("Sidecar session ready"), Session.IsReady()))
	{
		return false;
	}
	UMurimPlaytestHookSubsystem* Hooks = Session.Scope.World->GetGameInstance()->GetSubsystem<UMurimPlaytestHookSubsystem>();
	if (!TestNotNull(TEXT("PlaytestHookSubsystem valid"), Hooks))
	{
		return false;
	}
	SpawnHeroGroundSlab(*Session.Scope.World);
	Session.Mode->StartNewSession();
	Session.Mode->SetPlayMode(EMurimPlayMode::Hero);

	const FString PngPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation/sidecar_hero_test.png"));
	FString BeforeJson;
	TSharedPtr<FJsonObject> BeforeObj;
	if (TestTrue(TEXT("BuildCaptureMetaJson before audit"),
	             Hooks->BuildCaptureMetaJsonForTest(PngPath, FIntPoint(1920, 1080), false, BeforeJson)) &&
	    TestTrue(TEXT("Before sidecar JSON parses"), ParseJsonObjectString(BeforeJson, BeforeObj)))
	{
		VerifySidecarRootFields(*this, *BeforeObj, TEXT("LiveCity"), false, -1);
		const TSharedPtr<FJsonObject>* ActorObj = nullptr;
		if (TestTrue(TEXT("Before actorPose object"),
		             BeforeObj->TryGetObjectField(TEXT("actorPose"), ActorObj) && ActorObj))
		{
			VerifySidecarHeroPoseFields(*this, **ActorObj, false);
		}
	}

	const FString MoveAndAuditScript = TEXT(
	    "{\"schemaVersion\":1,\"id\":\"SIDECAR-HERO\",\"kind\":\"Assert\",\"steps\":["
	    "{\"op\":\"start_session\"},{\"op\":\"set_play_mode\",\"target\":\"hero\"},"
	    "{\"op\":\"toggle_hud\"},{\"op\":\"hero_shoulder_swap\"},"
	    "{\"op\":\"inject_key\",\"forward\":1},{\"op\":\"wait_seconds\",\"durationSec\":0.6},"
	    "{\"op\":\"inject_key\",\"forward\":0,\"right\":0},{\"op\":\"audit_materials\",\"flag\":true}]}");
	TestTrue(TEXT("Move + shoulder swap + audit script passed"), RunHardeningScript(*this, Session, MoveAndAuditScript));

	FString AfterJson;
	TSharedPtr<FJsonObject> AfterObj;
	if (TestTrue(TEXT("BuildCaptureMetaJson after audit"),
	             Hooks->BuildCaptureMetaJsonForTest(PngPath, FIntPoint(1920, 1080), false, AfterJson)) &&
	    TestTrue(TEXT("After sidecar JSON parses"), ParseJsonObjectString(AfterJson, AfterObj)))
	{
		VerifySidecarRootFields(*this, *AfterObj, TEXT("LiveCity"), true, 0);
		const TSharedPtr<FJsonObject>* ActorObj = nullptr;
		if (TestTrue(TEXT("After actorPose object"),
		             AfterObj->TryGetObjectField(TEXT("actorPose"), ActorObj) && ActorObj))
		{
			VerifySidecarHeroPoseFields(*this, **ActorObj, true);
			TestTrue(TEXT("actorPose.totalTravelCm > 20 after walk"),
			         (*ActorObj)->GetNumberField(TEXT("totalTravelCm")) > 20.0);
		}
	}
	return !HasAnyErrors();
}

// Batch isolation: clears synthetic keys, HeroWatchdog, diagnostic overrides, scale figure, and capture fallback state.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimBatchIsolationHardeningTest,
                                 "MurimGame.Runtime.PlaytestHardening.BatchIsolationAndReset",
                                 GMurimHardeningTestFlags)

bool FMurimBatchIsolationHardeningTest::RunTest(const FString& Parameters)
{
	FHardeningSession Session;
	if (!TestTrue(TEXT("Batch isolation session ready"), Session.IsReady()))
	{
		return false;
	}
	UMurimPlaytestHookSubsystem* Hooks = Session.Scope.World->GetGameInstance()->GetSubsystem<UMurimPlaytestHookSubsystem>();
	if (!TestNotNull(TEXT("PlaytestHookSubsystem valid"), Hooks))
	{
		return false;
	}
	SpawnHeroGroundSlab(*Session.Scope.World);
	AActor* VfxActor = Session.Scope.World->SpawnActor<AActor>();
	VfxActor->Tags.Add(MurimSceneTags::RainVfx);
	UNiagaraComponent* RainVfx = NewObject<UNiagaraComponent>(VfxActor, TEXT("BatchRainVfx"));
	RainVfx->SetForceSolo(true);
	RainVfx->bAutoActivate = false;
	RainVfx->RegisterComponent();
	VfxActor->SetRootComponent(RainVfx);
	Session.TimeWeather->ResolveWorldBindings();

	const FString BatchDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                         FString::Printf(TEXT("BatchIso_%s"), *FGuid::NewGuid().ToString()));
	IFileManager::Get().MakeDirectory(*BatchDir, true);
	const FString ScriptA = FPaths::Combine(BatchDir, TEXT("script_a.json"));
	const FString ScriptB = FPaths::Combine(BatchDir, TEXT("script_b.json"));
	FFileHelper::SaveStringToFile(
	    TEXT("{\"schemaVersion\":1,\"id\":\"ISO-A\",\"steps\":["
	         "{\"op\":\"start_session\"},{\"op\":\"set_play_mode\",\"target\":\"hero\"},"
	         "{\"op\":\"inject_key\",\"forward\":1},{\"op\":\"wait_seconds\",\"durationSec\":0.25},"
	         "{\"op\":\"show_layer\",\"target\":\"fog\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"bloom\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"sun_and_moon\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"urban_lights\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"engine_messages\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"weather_sprites\",\"flag\":false},"
	         "{\"op\":\"show_layer\",\"target\":\"force_lamps\",\"flag\":true},"
	         "{\"op\":\"scale_figure\",\"x\":0,\"y\":0,\"z\":200,\"flag\":true}]}"),
	    *ScriptA);
	FFileHelper::SaveStringToFile(
	    TEXT("{\"schemaVersion\":1,\"id\":\"ISO-B\",\"steps\":["
	         "{\"op\":\"assert_session_state\",\"target\":\"TitleScreen\"},{\"op\":\"wait_frames\",\"frames\":2}]}"),
	    *ScriptB);

	const int32 BaseStaticMeshes = CountWorldStaticMeshActors(*Session.Scope.World);
	FHardeningTempViewport TempVp;
	UGameViewportClient* Vp = TempVp.Get();
	if (TestNotNull(TEXT("Scoped GameViewportClient valid"), Vp))
	{
		TestTrue(TEXT("Loaded 2-script isolation batch"), Hooks->LoadPlaytestBatchList({ScriptA, ScriptB}));
		Vp->EngineShowFlags.SetRectLights(false);
		Vp->EngineShowFlags.SetAtmosphere(false);
		Hooks->SeedDirtyCaptureWaitStateForTest();
		for (int32 Frame = 0; Frame < 240 && Hooks->IsScriptRunning(); ++Frame)
		{
			Hooks->Tick(1.0f / 60.0f);
			Session.Controller->PlayerTick(1.0f / 60.0f);
			++GFrameCounter;
		}
		TestFalse(TEXT("Batch completed"), Hooks->IsScriptRunning());
		TestTrue(TEXT("Batch passed"), Hooks->DidAllBatchScriptsPass());
		TestEqual(TEXT("CompletedBatchScripts == 2"), Hooks->GetCompletedBatchCount(), 2);
		TestTrue(TEXT("Capture/render wait state cleaned by ResetScriptRunState"), Hooks->IsCaptureWaitStateCleanForTest());
		TestTrue(TEXT("Fog restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.Fog));
		TestTrue(TEXT("Atmosphere restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.Atmosphere));
		TestTrue(TEXT("Bloom restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.Bloom));
		TestTrue(TEXT("DirectionalLights restored after batch reset"),
		         static_cast<bool>(Vp->EngineShowFlags.DirectionalLights));
		TestTrue(TEXT("PointLights restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.PointLights));
		TestTrue(TEXT("SpotLights restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.SpotLights));
		TestTrue(TEXT("RectLights restored after batch reset"), static_cast<bool>(Vp->EngineShowFlags.RectLights));
		TestTrue(TEXT("Engine screen messages restored after batch reset"), GAreScreenMessagesEnabled);
		TestFalse(TEXT("Weather sprites unhidden after batch reset"), static_cast<bool>(RainVfx->bHiddenInGame));
		float LampEmission = -1.0f;
		float LampSpill = -1.0f;
		const bool bHasMpcLamp = Session.TimeWeather->ReadLampTestWeights(LampEmission, LampSpill);
		TestTrue(TEXT("Lamp spill weight restored to schedule"), FMath::IsNearlyEqual(LampSpill, 0.0f, 1e-3f));
		if (bHasMpcLamp)
		{
			TestTrue(TEXT("Lamp emission weight restored to schedule"), FMath::IsNearlyEqual(LampEmission, 0.0f, 1e-3f));
		}
		TestEqual(TEXT("Scale figure destroyed on batch reset"),
		          CountWorldStaticMeshActors(*Session.Scope.World), BaseStaticMeshes);
		TestEqual(TEXT("Hero watchdog stuck count 0"), Hooks->GetHeroStuckEventCount(), 0);
		Session.Mode->SetPlayMode(EMurimPlayMode::Inspection);
		Session.Mode->StartNewSession();
		const FMurimVec3 BeforePos = Session.Mode->GetGhostCamera()->GetPose().PositionCm;
		for (int32 TickIdx = 0; TickIdx < 6; ++TickIdx)
		{
			Session.Controller->PlayerTick(1.0f / 60.0f);
		}
		const FMurimVec3 AfterPos = Session.Mode->GetGhostCamera()->GetPose().PositionCm;
		TestTrue(TEXT("Cleared synthetic forward input leaves camera stationary"),
		         FVector::Dist(FVector(BeforePos.X, BeforePos.Y, BeforePos.Z),
		                       FVector(AfterPos.X, AfterPos.Y, AfterPos.Z)) < 1e-2);

		// Final batch script completion also restores show flags and restores GAreScreenMessagesEnabled to prior value.
		const bool bPrevScreenMessages = GAreScreenMessagesEnabled;
		GAreScreenMessagesEnabled = false;
		Vp->EngineShowFlags.SetRectLights(false);
		const FString FinalScript = FPaths::Combine(BatchDir, TEXT("script_final.json"));
		FFileHelper::SaveStringToFile(
		    TEXT("{\"schemaVersion\":1,\"id\":\"ISO-FINAL\",\"steps\":["
		         "{\"op\":\"show_layer\",\"target\":\"urban_lights\",\"flag\":false},"
		         "{\"op\":\"show_layer\",\"target\":\"engine_messages\",\"flag\":true}]}"),
		    *FinalScript);
		TestTrue(TEXT("Loaded final-script restore batch"), Hooks->LoadPlaytestBatchList({FinalScript}));
		for (int32 Frame = 0; Frame < 120 && Hooks->IsScriptRunning(); ++Frame)
		{
			Hooks->Tick(1.0f / 60.0f);
			++GFrameCounter;
		}
		TestFalse(TEXT("Final-script batch completed"), Hooks->IsScriptRunning());
		TestTrue(TEXT("Final batch restores PointLights"), static_cast<bool>(Vp->EngineShowFlags.PointLights));
		TestTrue(TEXT("Final batch restores SpotLights"), static_cast<bool>(Vp->EngineShowFlags.SpotLights));
		TestTrue(TEXT("Final batch restores RectLights"), static_cast<bool>(Vp->EngineShowFlags.RectLights));
		TestFalse(TEXT("Final batch restores GAreScreenMessagesEnabled to captured prior value"),
		          GAreScreenMessagesEnabled);
		GAreScreenMessagesEnabled = bPrevScreenMessages;
	}
	IFileManager::Get().DeleteDirectory(*BatchDir, false, true);
	return !HasAnyErrors();
}

// Screenshot timeout, empty bitmap, and PNG save failure must record failing assertions (while headless NullRHI stays clean).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimScreenshotFailureAssertionsTest,
                                 "MurimGame.Runtime.PlaytestHardening.ScreenshotFailureAssertions",
                                 GMurimHardeningTestFlags)

bool FMurimScreenshotFailureAssertionsTest::RunTest(const FString& Parameters)
{
	FHardeningSession Session;
	if (!TestTrue(TEXT("Screenshot hardening session ready"), Session.IsReady()))
	{
		return false;
	}
	UMurimPlaytestHookSubsystem* Hooks = Session.Scope.World->GetGameInstance()->GetSubsystem<UMurimPlaytestHookSubsystem>();
	if (!TestNotNull(TEXT("PlaytestHookSubsystem valid"), Hooks))
	{
		return false;
	}
	const FString PassScript =
	    TEXT("{\"schemaVersion\":1,\"id\":\"SHOT-CLEAN\",\"steps\":[{\"op\":\"wait_frames\",\"frames\":1}]}");

	// 1) Headless NullRHI (!bHasViewport) must NOT record a spurious timeout failure.
	TestTrue(TEXT("Reset script pass state (headless)"), RunHardeningScript(*this, Session, PassScript));
	TestFalse(TEXT("Headless wait completes immediately"),
	          Hooks->SimulateScreenshotTimeoutForTest(TEXT("headless.png"), 1, /*bHasViewport=*/false));
	TestTrue(TEXT("Headless timeout does not fail script"), Hooks->DidScriptPass());

	// 2) Active viewport waiting with frames left keeps waiting without failing; reaching 0 fails cleanly.
	TestTrue(TEXT("Reset script pass state (viewport timeout)"), RunHardeningScript(*this, Session, PassScript));
	TestTrue(TEXT("Viewport with frames left keeps waiting"),
	         Hooks->SimulateScreenshotTimeoutForTest(TEXT("timed_out.png"), 2, /*bHasViewport=*/true));
	TestTrue(TEXT("Still waiting has not failed yet"), Hooks->DidScriptPass());
	TestFalse(TEXT("Viewport reaching 0 frames ends wait"),
	          Hooks->SimulateScreenshotTimeoutForTest(TEXT("timed_out.png"), 1, /*bHasViewport=*/true));
	TestFalse(TEXT("Viewport timeout marks script failed"), Hooks->DidScriptPass());
	TestTrue(TEXT("Timeout recorded in assertion log"),
	         TelemetryAssertionsContain(*Hooks, TEXT("screenshot callback timed out")));

	// 3) Empty bitmap records failing assertion.
	TestTrue(TEXT("Reset script pass state (empty bitmap)"), RunHardeningScript(*this, Session, PassScript));
	Hooks->TriggerScreenshotCallbackForTest(TEXT("empty_shot.png"), FIntPoint(0, 0), {});
	TestFalse(TEXT("Empty bitmap marks script failed"), Hooks->DidScriptPass());
	TestTrue(TEXT("Empty bitmap recorded in assertion log"),
	         TelemetryAssertionsContain(*Hooks, TEXT("empty screenshot bitmap")));

	// 4) Bitmap dimension-product mismatch records failing assertion without hitting PNGCompressImageArray check().
	TestTrue(TEXT("Reset script pass state (dimension mismatch)"), RunHardeningScript(*this, Session, PassScript));
	const TArray<FColor> White2x2 = {FColor::White, FColor::White, FColor::White, FColor::White};
	Hooks->TriggerScreenshotCallbackForTest(TEXT("bad_dims.png"), FIntPoint(4, 4), White2x2);
	TestFalse(TEXT("Mismatched bitmap dimensions mark script failed"), Hooks->DidScriptPass());
	TestTrue(TEXT("Mismatched bitmap dimensions recorded in assertion log"),
	         TelemetryAssertionsContain(*Hooks, TEXT("invalid screenshot bitmap dimensions")));

	// 5) PNG save failure (target path is an existing directory) records failing assertion without LogError.
	const FString BlockedDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                           FString::Printf(TEXT("BlockedPng_%s"), *FGuid::NewGuid().ToString()));
	IFileManager::Get().MakeDirectory(*BlockedDir, true);
	TestTrue(TEXT("Reset script pass state (PNG save fail)"), RunHardeningScript(*this, Session, PassScript));
	Hooks->TriggerScreenshotCallbackForTest(BlockedDir, FIntPoint(2, 2), White2x2);
	TestFalse(TEXT("PNG save failure marks script failed"), Hooks->DidScriptPass());
	TestTrue(TEXT("PNG save failure recorded in assertion log"),
	         TelemetryAssertionsContain(*Hooks, TEXT("PNG save failed")));
	IFileManager::Get().DeleteDirectory(*BlockedDir, false, true);
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
