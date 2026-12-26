#include "Automation/MurimHeroPlaytest.h"

#if !UE_BUILD_SHIPPING

#include "AssetCompilingManager.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimPlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Dom/JsonObject.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/PlatformProperties.h"
#include "Hero/MurimHeroAnimInstance.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Hero/MurimHeroSurface.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "PipelineStateCache.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Settings/MurimUserSettings.h"
#include "ShaderCompiler.h"

#include <limits>

namespace MurimHeroPlaytestPrivate
{
// The reader in tools/hero/telemetry.py goes by these names, so the order here only has to match the Add calls below.
const TCHAR* const Columns[] = {
    // time and body
    TEXT("t"), TEXT("dt"), TEXT("x"), TEXT("y"), TEXT("z"), TEXT("vx"), TEXT("vy"), TEXT("vz"),
    // FMurimHeroMotion
    TEXT("gait"), TEXT("phase"), TEXT("phaseSec"), TEXT("speed"), TEXT("facing"), TEXT("torso"), TEXT("stride"),
    TEXT("stepsPerSec"), TEXT("stepLength"), TEXT("grounded"), TEXT("stairs"), TEXT("tread"), TEXT("rise"),
    TEXT("treadsPerStep"), TEXT("air"), TEXT("landSpeed"), TEXT("walkOn"), TEXT("jumpStarted"), TEXT("setSpeed"),
    // feet
    TEXT("lx"), TEXT("ly"), TEXT("lz"), TEXT("leftDown"), TEXT("rx"), TEXT("ry"), TEXT("rz"), TEXT("rightDown"),
    // which way the drawn body points, in world degrees
    TEXT("pelvisYaw"), TEXT("leftFootYaw"), TEXT("rightFootYaw"),
    // keys and look input used by this frame
    TEXT("forward"), TEXT("right"), TEXT("sprintKey"), TEXT("lookX"), TEXT("lookY"),
    // camera as drawn, and the pose behind it
    TEXT("cx"), TEXT("cy"), TEXT("cz"), TEXT("camYaw"), TEXT("camPitch"), TEXT("fov"), TEXT("distance"),
    TEXT("wantedDistance"), TEXT("side"), TEXT("opacity"), TEXT("pulledIn"), TEXT("autoTurn"),
    // hero on screen, as fractions of the frame from the top left
    TEXT("headX"), TEXT("headY"), TEXT("footX"), TEXT("footY"), TEXT("onScreen"),
    // world. The last four are places in the list of names, -1 for nothing
    TEXT("lensDry"), TEXT("heroDry"), TEXT("rescues"), TEXT("blockHeight"), TEXT("blocker"), TEXT("floor"),
    TEXT("lensIn"), TEXT("headHiddenBy")};
constexpr int32 ColumnCount = UE_ARRAY_COUNT(Columns);

constexpr int32 DefaultMaxRows = 120 * 180;
constexpr double WaypointReachCm = 40.0;
constexpr double SteerTurnDegPerSec = 360.0; // A quick but ordinary turn of the mouse
constexpr double SlowShare = 0.8;            // The snagging rule. Below this the log names what is in the way
constexpr double StuckSec = 3.0;
constexpr double PlacementSec = 1.0;
constexpr double PlacedNearCm = 50.0;  // One step up or down, and the push out of a wall
constexpr double HeadHeightCm = 158.0; // Middle of the face of a 1.68 m hero

int32 FramesFor(double Seconds, double FrameSec)
{
	return FMath::Max(1, FMath::RoundToInt32(Seconds / FrameSec));
}

/** The view that this frame is drawn with, after every camera modifier. */
FMinimalViewInfo DrawnView(const AMurimPlayerController* Controller)
{
	return Controller && Controller->PlayerCameraManager ? Controller->PlayerCameraManager->GetCameraCacheView()
	                                                     : FMinimalViewInfo();
}

FIntPoint ViewportSize(const AMurimPlayerController* Controller)
{
	int32 Width = 0;
	int32 Height = 0;
	if (Controller)
	{
		Controller->GetViewportSize(Width, Height);
	}
	return FIntPoint(Width, Height);
}

/** Fractions of the frame from the top left. False behind the lens. */
bool Project(const AMurimPlayerController* Controller, const FVector& Point, FVector2D& OutShare)
{
	OutShare = FVector2D(-1.0, -1.0);
	const FIntPoint Size = ViewportSize(Controller);
	if (Size.X <= 0 || Size.Y <= 0 || !UGameplayStatics::ProjectWorldToScreen(Controller, Point, OutShare))
	{
		return false;
	}
	OutShare /= FVector2D(Size);
	return true;
}

const TCHAR* SurfaceName(EMurimHeroSurface Surface)
{
	switch (Surface)
	{
	case EMurimHeroSurface::Structure:
		return TEXT("Structure");
	case EMurimHeroSurface::Door:
		return TEXT("Door");
	case EMurimHeroSurface::Furniture:
		return TEXT("Furniture");
	case EMurimHeroSurface::Foliage:
		return TEXT("Foliage");
	default:
		return TEXT("Other");
	}
}

FString Describe(const UPrimitiveComponent* Component)
{
	if (!Component)
	{
		return TEXT("nothing");
	}
	const UStaticMeshComponent* Piece = Cast<UStaticMeshComponent>(Component);
	const UStaticMesh* Mesh = Piece ? Piece->GetStaticMesh() : nullptr;
	return FString::Printf(TEXT("%s:%s:%s"), SurfaceName(FMurimHeroSurface::Classify(Component)),
	                       Mesh ? *Mesh->GetName() : *Component->GetName(),
	                       Component->GetOwner() ? *Component->GetOwner()->GetName() : TEXT(""));
}

/** Level heading in degrees, or not a number when the bones are missing. */
double LevelYaw(const FVector& Way)
{
	return Way.Size2D() > 0.1 ? FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X))
	                          : std::numeric_limits<double>::quiet_NaN();
}

FCollisionQueryParams WithoutHero(const AMurimHeroCharacter* Hero)
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroPlaytest), false);
	Params.AddIgnoredActor(Hero);
	return Params;
}
} // namespace MurimHeroPlaytestPrivate

namespace HeroTest = MurimHeroPlaytestPrivate;

bool FMurimHeroPlaytest::Execute(const FMurimPlaytestStep& Step, AMurimGameMode* GameMode,
                                 AMurimPlayerController* Controller, const FString& OutDir, FString& OutFault)
{
	if (!Step.Op.StartsWith(TEXT("hero_"), ESearchCase::CaseSensitive))
	{
		return false;
	}
	Mode = GameMode;
	PC = Controller;
	Hero = GameMode ? GameMode->GetHero() : nullptr;
	if (!Controller || !Hero.IsValid() || !GameMode->IsHeroActive())
	{
		OutFault = TEXT("no hero in play. The script needs \"playMode\": \"hero\" and a started session");
		return true;
	}
	if (!ExecuteDrive(Step) && !ExecutePress(Step) && !ExecuteLog(Step, OutDir, OutFault))
	{
		OutFault = TEXT("unknown hero step");
	}
	return true;
}

bool FMurimHeroPlaytest::ExecuteDrive(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("hero_place"))
	{
		Place(Step);
		return true;
	}
	const bool bHold = Step.Op == TEXT("hero_hold");
	const bool bRoute = Step.Op == TEXT("hero_route");
	if (!bHold && !bRoute && Step.Op != TEXT("hero_await"))
	{
		return false;
	}
	FramesLeft = HeroTest::FramesFor(Step.DurationSec, FrameSec);
	if (bHold)
	{
		Action = EAction::Hold;
		SetGait(Step.Gait);
		SetKeys(Step.Forward, Step.Right, Step.Gait == TEXT("sprint"));
		LookYawRate = Step.LookYawDegPerSec;
		LookPitchRate = Step.LookPitchDegPerSec;
		Look(LookYawRate * FrameSec, LookPitchRate * FrameSec);
		return true;
	}
	if (!bRoute)
	{
		Action = EAction::Await; // Keys stay as they are
		AwaitedState = Step.StateName;
		return true;
	}
	Action = EAction::Route;
	Path = Step.WaypointsCm;
	PathIndex = 0;
	bSteerByKeys = Step.bFlag;
	bDoorPressed = false;
	DoorWithinCm = Step.DoorWithinCm;
	BestRemainingCm = TNumericLimits<double>::Max();
	FramesWithoutProgress = 0;
	SetGait(Step.Gait);
	bKeySprint = Step.Gait == TEXT("sprint");
	AddEvent(TEXT("route_begin"));
	AdvanceRoute();
	return true;
}

bool FMurimHeroPlaytest::ExecutePress(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("hero_look"))
	{
		PC->InjectSyntheticMouseLook(FVector2D(Step.X, Step.Y));
		LookCountsX += Step.X;
		LookCountsY += Step.Y;
	}
	else if (Step.Op == TEXT("hero_jump"))
	{
		PC->InjectHeroJump();
		AddEvent(TEXT("key_jump"));
	}
	else if (Step.Op == TEXT("hero_walk_toggle"))
	{
		PC->InjectHeroWalkToggle();
		AddEvent(TEXT("key_walk"));
	}
	else if (Step.Op == TEXT("hero_swap"))
	{
		PC->InjectHeroShoulderSwap();
		AddEvent(TEXT("key_swap"));
	}
	else if (Step.Op == TEXT("hero_door"))
	{
		PressDoor();
	}
	else if (Step.Op == TEXT("hero_camera_option"))
	{
		return SetCameraOption(Step);
	}
	else if (Step.Op == TEXT("hero_mark"))
	{
		AddEvent(*Step.Target, Step.MinDelta > -1e11 ? Step.MinDelta : 0.0);
	}
	else
	{
		return false;
	}
	return true;
}

bool FMurimHeroPlaytest::ExecuteLog(const FMurimPlaytestStep& Step, const FString& OutDir, FString& OutFault)
{
	if (Step.Op == TEXT("hero_log_end"))
	{
		if (!bLogging)
		{
			OutFault = TEXT("no log is open");
		}
		else if (bLogFull || !WriteLog(true))
		{
			OutFault = bLogFull ? TEXT("the log ran out of rows") : TEXT("the log could not be written");
		}
		return true;
	}
	if (Step.Op != TEXT("hero_log_begin"))
	{
		return false;
	}
	if (bLogging || Step.OutputName.IsEmpty())
	{
		OutFault = TEXT("a log needs a name and the one before it closed");
		return true;
	}
	bLogging = true;
	bLogFull = false;
	LogPath = FPaths::Combine(OutDir, FPaths::GetCleanFilename(Step.OutputName));
	LogTimeSec = 0.0;
	LastFeet = Hero->GetFeetCm();
	RowCount = 0;
	MaxRows = Step.DurationSec > 0.0 ? HeroTest::FramesFor(Step.DurationSec, FrameSec) : HeroTest::DefaultMaxRows;
	Cells.Reset(MaxRows * HeroTest::ColumnCount);
	Events.Reset();
	Names.Reset();
	NameIndex.Reset();
	UMurimConfigFileLoader::LoadHeroCameraConfig(CameraConfig);
	return true;
}

void FMurimHeroPlaytest::Place(const FMurimPlaytestStep& Step)
{
	Finish(nullptr);
	SetKeys(0, 0, false);
	Hero->PlaceAt(FVector(Step.X, Step.Y, Step.Z), Step.YawDeg);
	if (PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->SetGameCameraCutThisFrame();
	}
	LastFeet = Hero->GetFeetCm();
	PlacedFeet = FVector(Step.X, Step.Y, Step.Z);
	SetupFault.Reset();
	// A test of falling says so. Everything else has to stand.
	PlacementFramesLeft =
	    Step.StateName == TEXT("airborne") ? 0 : HeroTest::FramesFor(HeroTest::PlacementSec, FrameSec);
	AddEvent(TEXT("place"));
}

/** She is only ever put down on paving or a floor. A second later she must be standing there, or the scene is wrong. */
void FMurimHeroPlaytest::CheckPlacement()
{
	if (PlacementFramesLeft <= 0 || --PlacementFramesLeft > 0 || !Hero.IsValid())
	{
		return;
	}
	const FVector Feet = Hero->GetFeetCm();
	FHitResult Floor;
	Hero->GetWorld()->SweepSingleByChannel(Floor, Feet + FVector(0.0, 0.0, 30.0), Feet - FVector(0.0, 0.0, 60.0),
	                                       FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(6.0f),
	                                       HeroTest::WithoutHero(Hero.Get()));
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Floor.GetComponent());
	const bool bOnProp = Surface == EMurimHeroSurface::Furniture || Surface == EMurimHeroSurface::Foliage;
	const TCHAR* Reason = !Hero->GetMotion().bGrounded ? TEXT("not standing after 1 s")
	                      : bOnProp                    ? TEXT("standing on a prop")
	                      : FVector::Dist2D(Feet, PlacedFeet) > HeroTest::PlacedNearCm
	                          ? TEXT("pushed away from the spot")
	                      : FMath::Abs(Feet.Z - PlacedFeet.Z) > HeroTest::PlacedNearCm ? TEXT("at another height")
	                                                                                   : nullptr;
	if (Reason)
	{
		SetupFault = FString::Printf(
		    TEXT("set-up fault: %s. Placed at %.0f, %.0f, %.0f, now at %.0f, %.0f, %.0f on %s"), Reason, PlacedFeet.X,
		    PlacedFeet.Y, PlacedFeet.Z, Feet.X, Feet.Y, Feet.Z, *HeroTest::Describe(Floor.GetComponent()));
		NewSetupFault = SetupFault;
	}
}

FString FMurimHeroPlaytest::TakeSetupFault()
{
	FString Fault = MoveTemp(NewSetupFault);
	NewSetupFault.Reset();
	return Fault;
}

int32 FMurimHeroPlaytest::CountCompiling()
{
	int32 Count = static_cast<int32>(PipelineStateCache::NumActivePrecacheRequests());
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
	{
		Count += FMath::Max(1, GShaderCompilingManager->GetNumRemainingJobs());
	}
#if WITH_EDITOR
	Count += FAssetCompilingManager::Get().GetNumRemainingAssets(); // "Preparing Textures", meshes and distance fields
#endif
	return Count;
}

bool FMurimHeroPlaytest::SetCameraOption(const FMurimPlaytestStep& Step)
{
	CameraOptions = UMurimUserSettings::GetHeroCameraOptions();
	if (Step.Target == TEXT("recenter"))
	{
		CameraOptions.bRecenter = Step.bFlag;
	}
	else if (Step.Target == TEXT("distance_scale"))
	{
		CameraOptions.DistanceScale = Step.MinDelta;
	}
	else if (Step.Target == TEXT("test_distance"))
	{
		SetTestDistance(Step.MinDelta);
		return true;
	}
	else
	{
		return false;
	}
	Hero->GetHeroCamera()->SetOptions(CameraOptions);
	AddEvent(*(TEXT("option_") + Step.Target), Step.Target == TEXT("recenter") ? Step.bFlag : Step.MinDelta);
	return true;
}

/**
 * The action check asks for 6 m and play stops at about 5 m. This moves the resting distance and nothing else, so the
 * camera's own 6 m limit, probes and fades still hold. Logs and pictures say so. Zero gives play its own distance back.
 */
void FMurimHeroPlaytest::SetTestDistance(double DistanceCm)
{
	FMurimHeroCameraConfig Config;
	UMurimConfigFileLoader::LoadHeroCameraConfig(Config);
	TestDistanceCm = FMath::Clamp(DistanceCm, 0.0, Config.MaxDistanceCm);
	if (TestDistanceCm > 0.0)
	{
		Config.Explore.DistanceCm = TestDistanceCm;
		Config.Sprint.DistanceCm = TestDistanceCm;
	}
	Hero->GetHeroCamera()->Configure(Config);
}

void FMurimHeroPlaytest::SetKeys(int32 Forward, int32 Right, bool bSprint)
{
	if (Forward != KeyForward || Right != KeyRight)
	{
		AddEvent(Forward || Right ? TEXT("key_move") : TEXT("key_release"), Forward * 10 + Right);
	}
	if (bSprint != bKeySprint)
	{
		AddEvent(TEXT("key_sprint"), bSprint);
	}
	KeyForward = Forward;
	KeyRight = Right;
	bKeySprint = bSprint;
	PC->InjectHeroMove(Forward, Right);
	PC->InjectHeroSprint(bSprint);
}

void FMurimHeroPlaytest::SetGait(const FString& Gait)
{
	const FMurimHeroMovementConfig& Config = Hero->GetHeroMovement()->GetHeroConfig();
	const bool bWalk = Gait == TEXT("walk");
	SetSpeedCmPerSec = bWalk                    ? Config.WalkSpeedCmPerSec
	                   : Gait == TEXT("sprint") ? Config.SprintSpeedCmPerSec
	                                            : Config.JogSpeedCmPerSec;
	// An empty gait leaves the toggle alone, for the check that it outlasts doors, stairs and jumps.
	if (!Gait.IsEmpty() && Hero->GetMotion().bWalkToggled != bWalk)
	{
		PC->InjectHeroWalkToggle();
		AddEvent(TEXT("key_walk"));
	}
	else if (Gait.IsEmpty() && Hero->GetMotion().bWalkToggled)
	{
		SetSpeedCmPerSec = Config.WalkSpeedCmPerSec;
	}
}

void FMurimHeroPlaytest::Look(double YawDeg, double PitchDeg)
{
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const double Sensitivity = Settings ? Settings->GetMouseLookSensitivity() : 1.0;
	const double DegPerCount = CameraConfig.MouseDegPerCount * FMath::Max(0.01, Sensitivity);
	const FVector2D Counts(YawDeg / DegPerCount, -PitchDeg / DegPerCount); // Screen down is positive
	if (!Counts.IsNearlyZero(1e-9))
	{
		PC->InjectSyntheticMouseLook(Counts);
		LookCountsX += Counts.X;
		LookCountsY += Counts.Y;
	}
}

void FMurimHeroPlaytest::PressDoor()
{
	bDoorPressed = true;
	AddEvent(TEXT("key_door"), PC->TriggerInteractDoor() ? 1.0 : 0.0);
}

void FMurimHeroPlaytest::Finish(const TCHAR* Reason)
{
	Action = EAction::None;
	LookYawRate = 0.0;
	LookPitchRate = 0.0;
	if (Reason)
	{
		AddEvent(Reason);
	}
}

bool FMurimHeroPlaytest::Advance()
{
	if (!PC.IsValid() || !Hero.IsValid())
	{
		Finish(nullptr);
		return false;
	}
	--FramesLeft;
	switch (Action)
	{
	case EAction::Hold:
		if (FramesLeft <= 0)
		{
			Finish(nullptr);
			return false;
		}
		Look(LookYawRate * FrameSec, LookPitchRate * FrameSec);
		return true;
	case EAction::Await:
		if (IsAwaitedStateReached())
		{
			Finish(TEXT("await_done"));
			return false;
		}
		if (FramesLeft <= 0)
		{
			Finish(TEXT("await_timeout"));
			return false;
		}
		return true;
	case EAction::Route:
		return AdvanceRoute();
	default:
		return false;
	}
}

bool FMurimHeroPlaytest::IsAwaitedStateReached() const
{
	const FMurimHeroMotion& Motion = Hero->GetMotion();
	if (AwaitedState == TEXT("airborne"))
	{
		return !Motion.bGrounded;
	}
	if (AwaitedState == TEXT("grounded"))
	{
		return Motion.bGrounded;
	}
	if (AwaitedState == TEXT("idle"))
	{
		return Motion.bGrounded && Motion.SpeedCmPerSec < 1.0;
	}
	return AwaitedState == TEXT("steady") && Motion.Phase == EMurimHeroPhase::Steady;
}

bool FMurimHeroPlaytest::AdvanceRoute()
{
	const FVector Feet = Hero->GetFeetCm();
	const FVector Target = FollowPath(Feet);
	const TCHAR* Ending = PathIndex >= Path.Num() ? TEXT("route_done")
	                      : FramesLeft <= 0       ? TEXT("route_timeout")
	                      : FramesWithoutProgress > HeroTest::FramesFor(HeroTest::StuckSec, FrameSec)
	                          ? TEXT("route_stuck")
	                          : nullptr;
	if (Ending)
	{
		SetKeys(0, 0, false);
		Finish(Ending);
		return false;
	}
	PressDoorWhenNear(Feet);
	const FVector Way = Target - Feet;
	const double WantedYawDeg = FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X));
	if (bSteerByKeys)
	{
		SteerByKeys(WantedYawDeg);
	}
	else
	{
		SteerByLook(WantedYawDeg);
	}
	return true;
}

/** Drops waypoints that have been passed and returns the point to walk at, a short way ahead along the line. */
FVector FMurimHeroPlaytest::FollowPath(const FVector& Feet)
{
	while (PathIndex < Path.Num())
	{
		const FVector2D Here(Feet);
		const FVector2D Next(Path[PathIndex]);
		const FVector2D From(PathIndex > 0 ? Path[PathIndex - 1] : Feet);
		const bool bPast = PathIndex > 0 && FVector2D::DotProduct(Here - Next, Next - From) > 0.0;
		if (FVector2D::Distance(Here, Next) > HeroTest::WaypointReachCm && !bPast)
		{
			break;
		}
		++PathIndex;
		BestRemainingCm = TNumericLimits<double>::Max();
	}
	if (PathIndex >= Path.Num())
	{
		return Feet;
	}
	const double Remaining = FVector::Dist2D(Feet, Path[PathIndex]);
	FramesWithoutProgress = Remaining < BestRemainingCm - 1.0 ? 0 : FramesWithoutProgress + 1;
	BestRemainingCm = FMath::Min(BestRemainingCm, Remaining);

	double Ahead = FMath::Clamp(Hero->GetMotion().SpeedCmPerSec * 0.3, 60.0, 180.0);
	const FVector From = PathIndex > 0 ? Path[PathIndex - 1] : Feet;
	FVector Point = FMath::ClosestPointOnSegment(FVector(Feet.X, Feet.Y, 0.0), FVector(From.X, From.Y, 0.0),
	                                             FVector(Path[PathIndex].X, Path[PathIndex].Y, 0.0));
	for (int32 Index = PathIndex; Index < Path.Num(); ++Index)
	{
		const FVector End(Path[Index].X, Path[Index].Y, 0.0);
		const double Length = FVector::Dist(Point, End);
		if (Length >= Ahead)
		{
			return Point + (End - Point) * (Ahead / Length);
		}
		Ahead -= Length;
		Point = End;
	}
	return Point;
}

void FMurimHeroPlaytest::SteerByLook(double WantedYawDeg)
{
	const double Error = FRotator::NormalizeAxis(WantedYawDeg - Hero->GetHeroCamera()->GetPose().YawDeg);
	const double Limit = HeroTest::SteerTurnDegPerSec * FrameSec;
	Look(FMath::Clamp(Error, -Limit, Limit), 0.0);
	SetKeys(1, 0, bKeySprint);
}

/** Hands off the mouse: the nearest of the eight key directions, kept until another one is clearly better. */
void FMurimHeroPlaytest::SteerByKeys(double WantedYawDeg)
{
	const double Bearing = FRotator::NormalizeAxis(WantedYawDeg - Hero->GetHeroCamera()->GetPose().YawDeg);
	const double Held =
	    FMath::RadiansToDegrees(FMath::Atan2(static_cast<double>(KeyRight), static_cast<double>(KeyForward)));
	if ((KeyForward || KeyRight) && FMath::Abs(FRotator::NormalizeAxis(Bearing - Held)) < 28.0)
	{
		return;
	}
	const int32 Eighth = (FMath::RoundToInt32(Bearing / 45.0) + 8) % 8; // Clockwise from forward
	static constexpr int32 ForwardOf[] = {1, 1, 0, -1, -1, -1, 0, 1};
	static constexpr int32 RightOf[] = {0, 1, 1, 1, 0, -1, -1, -1};
	SetKeys(ForwardOf[Eighth], RightOf[Eighth], bKeySprint);
}

void FMurimHeroPlaytest::PressDoorWhenNear(const FVector& Feet)
{
	const FMurimDoorTargetInfo& Door = Hero->GetDoorTargetInfo();
	if (DoorWithinCm > 0.0 && !bDoorPressed && Door.bHasTarget && PathIndex < Path.Num() &&
	    FVector::Dist2D(Feet, Path[PathIndex]) <= DoorWithinCm)
	{
		PressDoor();
	}
}

void FMurimHeroPlaytest::AddEvent(const TCHAR* Name, double Value)
{
	if (bLogging)
	{
		Events.Add(FEvent{LogTimeSec, Name, Value});
	}
}

int32 FMurimHeroPlaytest::NameOf(const UPrimitiveComponent* Component)
{
	if (!Component)
	{
		return INDEX_NONE;
	}
	if (const int32* Known = NameIndex.Find(Component))
	{
		return *Known;
	}
	Names.Add(HeroTest::Describe(Component));
	return NameIndex.Add(Component, Names.Num() - 1);
}

void FMurimHeroPlaytest::Observe(double DeltaSeconds, AMurimGameMode* GameMode, AMurimPlayerController* Controller)
{
	FrameSec = DeltaSeconds > 0.0 ? DeltaSeconds : FrameSec;
	CheckPlacement();
	if (!bLogging)
	{
		LookCountsX = LookCountsY = 0.0;
		return;
	}
	Mode = GameMode;
	PC = Controller;
	Hero = GameMode ? GameMode->GetHero() : nullptr;
	LogTimeSec += DeltaSeconds;
	if (!Controller || !Hero.IsValid() || RowCount >= MaxRows)
	{
		bLogFull = bLogFull || RowCount >= MaxRows;
		return;
	}
	const FVector Feet = Hero->GetFeetCm();
	Add(LogTimeSec);
	Add(DeltaSeconds);
	AddMotionCells(Feet);
	AddFeetCells();
	AddDrawnDirectionCells();
	for (const double Input : {static_cast<double>(KeyForward), static_cast<double>(KeyRight), bKeySprint ? 1.0 : 0.0,
	                           LookCountsX, LookCountsY})
	{
		Add(Input);
	}
	LookCountsX = LookCountsY = 0.0;
	AddCameraCells(Feet);
	AddWorldCells(Feet);
	LastFeet = Feet;
	++RowCount;
	checkf(Cells.Num() == RowCount * HeroTest::ColumnCount, TEXT("hero telemetry columns and cells disagree"));
}

void FMurimHeroPlaytest::AddMotionCells(const FVector& Feet)
{
	const FMurimHeroMotion& Motion = Hero->GetMotion();
	const FVector Moved = (Feet - LastFeet) / FMath::Max(FrameSec, 1e-6); // What the body did, not what the model says
	for (const double Value : {Feet.X,
	                           Feet.Y,
	                           Feet.Z,
	                           Moved.X,
	                           Moved.Y,
	                           Moved.Z,
	                           static_cast<double>(Motion.Gait),
	                           static_cast<double>(Motion.Phase),
	                           Motion.PhaseTimeSec,
	                           Motion.SpeedCmPerSec,
	                           Motion.FacingYawDeg,
	                           Motion.TorsoYawDeg,
	                           Motion.Stride01,
	                           Motion.StepsPerSec,
	                           Motion.StepLengthCm,
	                           Motion.bGrounded ? 1.0 : 0.0,
	                           Motion.bStairs ? 1.0 : 0.0,
	                           Motion.TreadDepthCm,
	                           Motion.RiseCm,
	                           Motion.TreadsPerStep,
	                           Motion.AirTimeSec,
	                           Motion.LandSpeedCmPerSec,
	                           Motion.bWalkToggled ? 1.0 : 0.0,
	                           Motion.bJumpStarted ? 1.0 : 0.0,
	                           SetSpeedCmPerSec})
	{
		Add(Value);
	}
}

void FMurimHeroPlaytest::AddFeetCells()
{
	const UMurimHeroAnimInstance* Anim = Hero->GetHeroAnim();
	for (const bool bLeft : {true, false})
	{
		FVector Sole = FVector::ZeroVector;
		const bool bDown = Anim && Anim->GetFootContact(bLeft, Sole);
		Add(Sole.X);
		Add(Sole.Y);
		Add(Sole.Z);
		Add(bDown ? 1.0 : 0.0);
	}
}

/** From the finished pose. The feet can toe out, so the pelvis is read from the line across the hips. */
void FMurimHeroPlaytest::AddDrawnDirectionCells()
{
	const USkeletalMeshComponent* Body = Hero->GetMesh();
	const auto Between = [Body](const TCHAR* From, const TCHAR* To)
	{
		return Body && Body->GetBoneIndex(From) != INDEX_NONE && Body->GetBoneIndex(To) != INDEX_NONE
		           ? Body->GetBoneLocation(To) - Body->GetBoneLocation(From)
		           : FVector::ZeroVector;
	};
	const FVector Across = Between(TEXT("thigh_l"), TEXT("thigh_r"));
	Add(HeroTest::LevelYaw(FVector(Across.Y, -Across.X, 0.0)));
	Add(HeroTest::LevelYaw(Between(TEXT("foot_l"), TEXT("ball_l"))));
	Add(HeroTest::LevelYaw(Between(TEXT("foot_r"), TEXT("ball_r"))));
}

void FMurimHeroPlaytest::AddCameraCells(const FVector& Feet)
{
	const FMinimalViewInfo View = HeroTest::DrawnView(PC.Get());
	const FMurimHeroCameraPose& Pose = Hero->GetHeroCamera()->GetPose();
	const double Yaw = FMath::DegreesToRadians(View.Rotation.Yaw);
	const FVector ToHero = Feet - View.Location;
	// Level, from the drawn lens to the hero's upright axis, along the view. This is how the baseline states distance.
	const double Distance = ToHero.X * FMath::Cos(Yaw) + ToHero.Y * FMath::Sin(Yaw);
	const double Side = ToHero.X * FMath::Sin(Yaw) - ToHero.Y * FMath::Cos(Yaw); // Positive with the lens to the right
	const FVector HeadTop = Feet + FVector(0.0, 0.0, Hero->GetHeroMovement()->GetHeroConfig().HeroHeightCm);
	FVector2D Head;
	FVector2D Foot;
	const bool bHead = HeroTest::Project(PC.Get(), HeadTop, Head);
	const bool bFoot = HeroTest::Project(PC.Get(), Feet, Foot);
	for (const double Value :
	     {View.Location.X, View.Location.Y, View.Location.Z, static_cast<double>(View.Rotation.Yaw),
	      static_cast<double>(View.Rotation.Pitch), static_cast<double>(View.FOV), Distance, Pose.WantedDistanceCm,
	      Side, Pose.HeroOpacity, Pose.bPulledIn ? 1.0 : 0.0, Pose.bAutoTurning ? 1.0 : 0.0, Head.X, Head.Y, Foot.X,
	      Foot.Y, bHead && bFoot ? 1.0 : 0.0})
	{
		Add(Value);
	}
}

void FMurimHeroPlaytest::AddWorldCells(const FVector& Feet)
{
	UWorld* World = Hero->GetWorld();
	const FCollisionQueryParams Params = HeroTest::WithoutHero(Hero.Get());
	const FVector Lens = HeroTest::DrawnView(PC.Get()).Location;
	const UMurimTimeWeatherSubsystem* Weather = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	const auto IsDry = [Weather](const FVector& Point)
	{ return Weather && Weather->GetShelterGrid().IsPointSheltered(Point.X, Point.Y, Point.Z); };
	Add(IsDry(Lens) ? 1.0 : 0.0);
	Add(IsDry(Feet + FVector(0.0, 0.0, HeroTest::HeadHeightCm)) ? 1.0 : 0.0);

	Add(Hero->GetRescueCount());
	double BlockHeight = 0.0;
	const int32 Blocker = FindBlocker(BlockHeight);
	Add(BlockHeight);
	Add(Blocker);

	FHitResult Floor;
	World->SweepSingleByChannel(Floor, Feet + FVector(0.0, 0.0, 30.0), Feet - FVector(0.0, 0.0, 60.0), FQuat::Identity,
	                            ECC_Pawn, FCollisionShape::MakeSphere(6.0f), Params);
	Add(NameOf(Floor.GetComponent()));

	// 13 cm reaches the corner of the picture at 75 degrees, so nothing solid may be nearer to the lens than that.
	TArray<FOverlapResult> Found;
	World->OverlapMultiByChannel(Found, Lens, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(13.0f),
	                             Params);
	const FOverlapResult* Solid = Found.FindByPredicate([](const FOverlapResult& Overlap)
	                                                    { return Overlap.bBlockingHit && Overlap.GetComponent(); });
	Add(NameOf(Solid ? Solid->GetComponent() : nullptr));

	FHitResult Sight;
	World->LineTraceSingleByChannel(Sight, Lens, Feet + FVector(0.0, 0.0, HeroTest::HeadHeightCm), ECC_Visibility,
	                                Params);
	Add(NameOf(Sight.GetComponent()));
}

/** What stands in front of a hero who is slower than the keys ask for. */
int32 FMurimHeroPlaytest::FindBlocker(double& OutHeightCm)
{
	const FMurimHeroMotion& Motion = Hero->GetMotion();
	const double Moved = FVector::Dist2D(Hero->GetFeetCm(), LastFeet) / FMath::Max(FrameSec, 1e-6);
	if ((KeyForward == 0 && KeyRight == 0) || !Motion.bGrounded || Moved >= HeroTest::SlowShare * SetSpeedCmPerSec)
	{
		return INDEX_NONE;
	}
	const double ViewYaw = Hero->GetHeroCamera()->GetPose().YawDeg;
	const FVector Way = FRotator(0.0, ViewYaw, 0.0).RotateVector(FVector(KeyForward, KeyRight, 0.0).GetSafeNormal());
	const UCapsuleComponent* Body = Hero->GetCapsuleComponent();
	const FVector Start = Hero->GetActorLocation() + FVector(0.0, 0.0, 2.0);
	FHitResult Hit;
	Hero->GetWorld()->SweepSingleByChannel(Hit, Start, Start + Way * 12.0, FQuat::Identity, ECC_Pawn,
	                                       Body->GetCollisionShape(), HeroTest::WithoutHero(Hero.Get()));
	OutHeightCm = Hit.bBlockingHit ? Hit.ImpactPoint.Z - Hero->GetFeetCm().Z : 0.0;
	return NameOf(Hit.GetComponent());
}

void FMurimHeroPlaytest::Close()
{
	Action = EAction::None;
	PlacementFramesLeft = 0;
	if (bLogging)
	{
		WriteLog(false);
	}
	if (Hero.IsValid())
	{
		SetTestDistance(0.0);
		Hero->GetHeroCamera()->SetOptions(UMurimUserSettings::GetHeroCameraOptions());
	}
}

void FMurimHeroPlaytest::WriteEvents(FLogWriter& Writer) const
{
	Writer.WriteArrayStart(TEXT("events"));
	for (const FEvent& Event : Events)
	{
		Writer.WriteObjectStart();
		Writer.WriteValue(TEXT("t"), Event.TimeSec);
		Writer.WriteValue(TEXT("name"), Event.Name);
		Writer.WriteValue(TEXT("value"), Event.Value);
		Writer.WriteObjectEnd();
	}
	Writer.WriteArrayEnd();
}

void FMurimHeroPlaytest::WriteRows(FLogWriter& Writer) const
{
	Writer.WriteArrayStart(TEXT("rows"));
	for (int32 Row = 0; Row < RowCount; ++Row)
	{
		Writer.WriteArrayStart();
		for (int32 Column = 0; Column < HeroTest::ColumnCount; ++Column)
		{
			const double Value = Cells[Row * HeroTest::ColumnCount + Column];
			if (FMath::IsFinite(Value))
			{
				Writer.WriteRawJSONValue(FString::Printf(TEXT("%.4f"), Value));
			}
			else
			{
				Writer.WriteNull();
			}
		}
		Writer.WriteArrayEnd();
	}
	Writer.WriteArrayEnd();
}

bool FMurimHeroPlaytest::WriteLog(bool bCompleted)
{
	bLogging = false;
	const FIntPoint Size = HeroTest::ViewportSize(PC.Get());
	const UWorld* World = PC.IsValid() ? PC->GetWorld() : nullptr;
	FString Json;
	Json.Reserve(Cells.Num() * 9);
	const TSharedRef<FLogWriter> Writer = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Json);
	Writer->WriteObjectStart();
	Writer->WriteValue(TEXT("schemaVersion"), 1);
	Writer->WriteValue(TEXT("checkId"), CheckId);
	Writer->WriteValue(TEXT("runId"), RunId);
	Writer->WriteValue(TEXT("completed"), bCompleted && !bLogFull);
	Writer->WriteValue(TEXT("setupFault"), SetupFault);
	Writer->WriteValue(TEXT("testDistanceCm"), TestDistanceCm);
	Writer->WriteValue(TEXT("frameSec"), FrameSec);
	Writer->WriteValue(TEXT("viewport"), TArray<int32>{Size.X, Size.Y});
	Writer->WriteValue(TEXT("map"), World ? World->GetOutermost()->GetName() : FString());
	Writer->WriteValue(TEXT("packaged"), FPlatformProperties::RequiresCookedData());
	Writer->WriteValue(TEXT("mouseDegPerCount"), CameraConfig.MouseDegPerCount);
	Writer->WriteValue(TEXT("sensitivity"),
	                   UMurimUserSettings::Get() ? UMurimUserSettings::Get()->GetMouseLookSensitivity() : 1.0f);
	Writer->WriteArrayStart(TEXT("columns"));
	for (const TCHAR* Column : HeroTest::Columns)
	{
		Writer->WriteValue(Column);
	}
	Writer->WriteArrayEnd();
	Writer->WriteValue(TEXT("names"), Names);
	WriteEvents(*Writer);
	WriteRows(*Writer);
	Writer->WriteObjectEnd();
	Cells.Reset();
	return Writer->Close() &&
	       FFileHelper::SaveStringToFile(Json, *LogPath, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void FMurimHeroPlaytest::AppendMetadata(FJsonObject& Root, const AMurimGameMode* GameMode) const
{
	const AMurimHeroCharacter* Body = GameMode && GameMode->IsHeroActive() ? GameMode->GetHero() : nullptr;
	if (!Body)
	{
		return;
	}
	const FVector Feet = Body->GetFeetCm();
	const FMurimHeroCameraPose& Pose = Body->GetHeroCamera()->GetPose();
	const FMurimHeroMotion& Motion = Body->GetMotion();
	const TSharedRef<FJsonObject> Data = MakeShared<FJsonObject>();
	Data->SetNumberField(TEXT("feetXCm"), Feet.X);
	Data->SetNumberField(TEXT("feetYCm"), Feet.Y);
	Data->SetNumberField(TEXT("feetZCm"), Feet.Z);
	Data->SetNumberField(TEXT("distanceCm"), Pose.DistanceCm);
	Data->SetNumberField(TEXT("sideOffsetCm"), Pose.SideOffsetCm);
	Data->SetNumberField(TEXT("opacity"), Pose.HeroOpacity);
	Data->SetNumberField(TEXT("gait"), static_cast<int32>(Motion.Gait));
	Data->SetNumberField(TEXT("phase"), static_cast<int32>(Motion.Phase));
	Data->SetNumberField(TEXT("speedCmPerSec"), Motion.SpeedCmPerSec);
	Data->SetBoolField(TEXT("grounded"), Motion.bGrounded);
	Data->SetNumberField(TEXT("testDistanceCm"), TestDistanceCm);
	Data->SetStringField(TEXT("setupFault"), SetupFault);
	Data->SetNumberField(TEXT("stillCompiling"), CountCompiling());
	Root.SetObjectField(TEXT("hero"), Data);
}

#endif
