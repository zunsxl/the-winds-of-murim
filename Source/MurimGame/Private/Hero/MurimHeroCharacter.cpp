#include "Hero/MurimHeroCharacter.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Hero/MurimHeroAnimInstance.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroMovementComponent.h"
#include "Hero/MurimHeroSurface.h"
#include "Misc/PackageName.h"
#include "World/MurimBerthActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
#if !UE_BUILD_SHIPPING
/** Plain decimals only. IsNumeric lets a lone sign or point through. */
bool ParseHealth(const FString& Word, float& OutHealth)
{
	const bool bHasDigit = Word.GetCharArray().ContainsByPredicate([](TCHAR Letter) { return FChar::IsDigit(Letter); });
	return bHasDigit && Word.IsNumeric() && LexTryParseString(OutHealth, *Word) && FMath::IsFinite(OutHealth);
}

void SetHeroHealth(const TArray<FString>& Args, UWorld* World, FOutputDevice& Output)
{
	float Value = 0.0f;
	if (Args.Num() != 1 || !ParseHealth(Args[0], Value))
	{
		Output.Log(TEXT("Usage: Murim.Hero.Health <0..100>"));
		return;
	}
	const AMurimGameMode* Mode = World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
	if (!Mode || !Mode->IsHeroActive())
	{
		Output.Log(TEXT("Murim.Hero.Health needs an active hero."));
		return;
	}
	Mode->GetHero()->SetHealth(Value);
}

const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    HeroHealthCommand(TEXT("Murim.Hero.Health"), TEXT("Set the active hero's HP (0 to 100) for HUD inspection."),
                      FConsoleCommandWithWorldArgsAndOutputDeviceDelegate::CreateStatic(&SetHeroHealth), ECVF_Cheat);
#endif
const TCHAR* const HeroMeshPackage = TEXT("/Game/Characters/HuaYan/SK_HuaYan");

constexpr double SafeCheckEverySec = 0.25;
constexpr double WideRoomCm = 160.0; // No edge within this, where the place has the room
constexpr double MostWayBackCm =
    1000.0; // On a long pier or ledge, level ground with an edge near beats going back further
constexpr double SafeDropCm = 50.0;
constexpr double SafeAboveWaterCm = 15.0;
constexpr double SafeInsideEdgeCm = 60.0;
constexpr double StandAfterRescueSec = 0.35;

constexpr double ChestCm = 125.0;
constexpr double SlowestDoorSec = 0.75; // A courtyard gate. Reached this early, it is open when the hero arrives
constexpr double DoorSweepCm = 30.0;
constexpr double DoorProximityPaddingCm = 350.0; // Covers widest courtyard gate span + chest height + sweep radius
constexpr int32 DoorBubbleMinCount = 8;
constexpr double MovingCmPerSec = 50.0;
constexpr double PoseDirtyMoveCm = 2.0;
constexpr double PoseDirtyYawDeg = 1.0;

FVector2D DirectionOf(double YawDeg)
{
	return FVector2D(FRotator(0.0, YawDeg, 0.0).Vector());
}

bool IsFurniture(const UPrimitiveComponent* Component)
{
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Component);
	return Surface == EMurimHeroSurface::Furniture || Surface == EMurimHeroSurface::Foliage;
}

/** Yaw of the way the rest pose faces, read from its hips, so that any import orientation ends up facing +X. */
double RestPoseYawDeg(const USkeletalMesh& Mesh)
{
	const FReferenceSkeleton& Skeleton = Mesh.GetRefSkeleton();
	const int32 Left = Skeleton.FindBoneIndex(TEXT("thigh_l"));
	const int32 Right = Skeleton.FindBoneIndex(TEXT("thigh_r"));
	if (Left == INDEX_NONE || Right == INDEX_NONE)
	{
		return 0.0;
	}
	const FVector Across =
	    Mesh.GetComposedRefPoseMatrix(Right).GetOrigin() - Mesh.GetComposedRefPoseMatrix(Left).GetOrigin();
	return Across.Size2D() > 1.0 ? FMath::RadiansToDegrees(FMath::Atan2(Across.Y, Across.X)) - 90.0 : 0.0;
}
} // namespace

AMurimHeroCharacter::AMurimHeroCharacter(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer.SetDefaultSubobjectClass<UMurimHeroMovementComponent>(CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bUseControllerRotationYaw = false;
	HeroMovement = Cast<UMurimHeroMovementComponent>(GetCharacterMovement());
	HeroCamera = CreateDefaultSubobject<UMurimHeroCameraComponent>(TEXT("HeroCamera"));
	HeroCamera->SetupAttachment(GetCapsuleComponent());
	GetMesh()->SetAnimInstanceClass(UMurimHeroAnimInstance::StaticClass());
	// The parked inspection camera is an unseen ball in the street. It must not stop the hero.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_MurimGhostCamera, ECR_Ignore);
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision); // The capsule is the only body the world meets
}

void AMurimHeroCharacter::SetHealth(float Value)
{
	if (FMath::IsFinite(Value))
	{
		Health = FMath::Clamp(Value, 0.0f, MaxHealth);
	}
}

float AMurimHeroCharacter::TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator,
                                      AActor* DamageCauser)
{
	if (!CanBeDamaged() || !FMath::IsFinite(DamageAmount) || DamageAmount <= 0.0f || Health <= 0.0f)
	{
		return 0.0f;
	}
	const float Applied =
	    Super::TakeDamage(FMath::Min(DamageAmount, Health), DamageEvent, EventInstigator, DamageCauser);
	SetHealth(Health - Applied);
	return Applied;
}

void AMurimHeroCharacter::BeginPlay()
{
	Super::BeginPlay();
	FMurimHeroMovementConfig Movement;
	UMurimConfigFileLoader::LoadHeroMovementConfig(Movement);
	FMurimHeroCameraConfig Camera;
	UMurimConfigFileLoader::LoadHeroCameraConfig(Camera);
	GetCapsuleComponent()->SetCapsuleSize(static_cast<float>(Movement.CapsuleRadiusCm),
	                                      static_cast<float>(Movement.CapsuleHalfHeightCm));
	HeroMovement->Configure(Movement);
	HeroCamera->Configure(Camera);

	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	FMurimShuangjinBoundsConfig Bounds;
	UMurimConfigFileLoader::LoadShuangjinBoundsConfig(Bounds);
	SetSurroundings(Bounds);
	LoadBody();
	// Body, then this actor (rescue, doors, camera), then the pose.
	GetMesh()->AddTickPrerequisiteActor(this);
}

void AMurimHeroCharacter::CollectPreloadAssetPaths(TArray<FSoftObjectPath>& OutPaths)
{
	if (FPackageName::DoesPackageExist(HeroMeshPackage))
	{
		OutPaths.AddUnique(FSoftObjectPath(
		    FString::Printf(TEXT("%s.%s"), HeroMeshPackage, *FPackageName::GetShortName(HeroMeshPackage))));
	}
	UMurimHeroAnimInstance::CollectPreloadClipPaths(OutPaths);
}

void AMurimHeroCharacter::LoadBody()
{
	USkeletalMeshComponent* Body = GetMesh();
	double YawDeg = 0.0;
	if (!Body->GetSkeletalMeshAsset())
	{
		const FString ObjectPath =
		    FString::Printf(TEXT("%s.%s"), HeroMeshPackage, *FPackageName::GetShortName(HeroMeshPackage));
		USkeletalMesh* LoadedMesh = FindObject<USkeletalMesh>(nullptr, *ObjectPath);
		if (!LoadedMesh && FPackageName::DoesPackageExist(HeroMeshPackage))
		{
			LoadedMesh = TSoftObjectPtr<USkeletalMesh>(FSoftObjectPath(ObjectPath)).LoadSynchronous();
		}
		if (LoadedMesh)
		{
			Body->SetSkeletalMeshAsset(LoadedMesh);
		}
	}
	if (const USkeletalMesh* Shape = Body->GetSkeletalMeshAsset())
	{
		YawDeg = -RestPoseYawDeg(*Shape);
	}
	else
	{
		static bool bLogged = false;
		UE_CLOG(!bLogged, LogMurimGame, Warning, TEXT("Hero mesh %s is not here yet. The hero moves without a body."),
		        HeroMeshPackage);
		bLogged = true;
	}
	Body->SetRelativeRotation(FRotator(0.0, YawDeg, 0.0));
	Body->SetBoundsScale(1.2f); // Hair swings out behind the body. Without this it is culled at the edge of the screen
	ShowBodyOnSteps();
}

void AMurimHeroCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bSimulationPaused)
	{
		return;
	}
	if (HeroMovement->ConsumeRescueRequest() || IsLost())
	{
		ReturnToSafeGround();
	}
	else
	{
		RememberSafeGround(DeltaSeconds);
	}
	ShowBodyOnSteps();
	RefreshDoorTarget();
	HeroCamera->StepCamera(DeltaSeconds);
}

// --- Standing somewhere --------------------------------------------------------------------------------------------

FVector AMurimHeroCharacter::GetFeetCm() const
{
	const double DownCm = GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + UMurimHeroMovementComponent::FloorGapCm;
	return GetActorLocation() - FVector(0.0, 0.0, DownCm);
}

bool AMurimHeroCharacter::FindFloor(const FVector& NearFeetCm, FVector& OutFeetCm) const
{
	const UWorld* World = GetWorld();
	const float Radius = GetCapsuleComponent()->GetScaledCapsuleRadius();
	const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Radius, Half);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroPlace), false, this);
	const FCollisionResponseParams Responses(GetCapsuleComponent()->GetCollisionResponseToChannels());
	const double Step = HeroMovement->MaxStepHeight;
	for (const double Above : {Step, 0.5 * Step, 3.0})
	{
		const FVector From = NearFeetCm + FVector(0.0, 0.0, Half + Above);
		FHitResult Hit;
		if (World &&
		    World->SweepSingleByChannel(Hit, From, From - FVector(0.0, 0.0, Above + Step), FQuat::Identity, ECC_Pawn,
		                                Shape, Params, Responses) &&
		    !Hit.bStartPenetrating && Hit.ImpactNormal.Z >= HeroMovement->GetWalkableFloorZ() &&
		    !IsFurniture(Hit.GetComponent()))
		{
			OutFeetCm = Hit.Location - FVector(0.0, 0.0, Half);
			return true;
		}
	}
	// Something stands on the spot, or there is nothing under it. The real floor beside it will do.
	return HeroMovement->FindFreeFloor(NearFeetCm, FVector2D::ZeroVector, false, OutFeetCm);
}

void AMurimHeroCharacter::PlaceAt(const FVector& FeetCm, double YawDeg)
{
	FVector Feet = FeetCm;
	const bool bFloor = FindFloor(FeetCm, Feet);
	const double UpCm = GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + UMurimHeroMovementComponent::FloorGapCm;
	SetActorLocationAndRotation(Feet + FVector(0.0, 0.0, UpCm), FRotator(0.0, YawDeg, 0.0), false, nullptr,
	                            ETeleportType::ResetPhysics);
	HeroMovement->ResetMotion(YawDeg);
	HeroMovement->SetMovementMode(bFloor ? MOVE_Walking : MOVE_Falling);
	const bool bDry = Feet.Z >= WaterZCm + SafeAboveWaterCm;
	if ((bFloor && bDry) || !bHasSafeGround)
	{
		LastSafeFeetCm = Feet;
		LastSafeYawDeg = YawDeg;
		bHasSafeGround = bFloor && bDry;
	}
	SafeCheckSec = 0.0;
	bDoorTargetCacheValid = false;
	bSafeCheckCacheValid = false;
	ShowBodyOnSteps();
	HeroCamera->SnapBehindHero(YawDeg);
	CutView();
}

/** The engine notices a cut by itself only past 75 degrees or 100 m. Coming back from the water is far less. */
void AMurimHeroCharacter::CutView() const
{
	const UWorld* World = GetWorld();
	const APlayerController* Viewer = World ? World->GetFirstPlayerController() : nullptr;
	if (Viewer && Viewer->PlayerCameraManager && Viewer->GetViewTarget() == this)
	{
		Viewer->PlayerCameraManager->SetGameCameraCutThisFrame();
	}
}

/** Lifts or lowers the drawn body to the even slope of a stair, and lets a single step up take a moment to show. */
void AMurimHeroCharacter::ShowBodyOnSteps()
{
	const double DownCm = GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + UMurimHeroMovementComponent::FloorGapCm;
	const FVector Wanted(0.0, 0.0, HeroMovement->GetVisualOffsetCm() - DownCm);
	if (!GetMesh()->GetRelativeLocation().Equals(Wanted, 0.01))
	{
		GetMesh()->SetRelativeLocation(Wanted);
	}
}

// --- Always a way back ---------------------------------------------------------------------------------------------

void AMurimHeroCharacter::SetSurroundings(const FMurimShuangjinBoundsConfig& Bounds)
{
	WaterZCm = Bounds.WaterSurfaceZCm;
	PlayableBounds = FBox2D(FVector2D(Bounds.PlayableMinXCm, Bounds.PlayableMinYCm),
	                        FVector2D(Bounds.PlayableMaxXCm, Bounds.PlayableMaxYCm));
	bSafeCheckCacheValid = false;
	HeroMovement->SetPlayableBounds(PlayableBounds, Bounds.SoftClampMarginCm);
}

bool AMurimHeroCharacter::IsLost() const
{
	const FVector Feet = GetFeetCm();
	return Feet.ContainsNaN() || Feet.Z < WaterZCm || !PlayableBounds.IsInside(FVector2D(Feet));
}

/** Back to level ground well away from the edge, facing inland, so that a key still held leads away from the water. */
void AMurimHeroCharacter::ReturnToSafeGround()
{
	++RescueCount;
	const FVector Back = LastSafeFeetCm;
	const FVector Inland = Back - GetFeetCm();
	const bool bKnown = !Inland.ContainsNaN() && Inland.Size2D() > 20.0;
	const double YawDeg = bKnown ? FMath::RadiansToDegrees(FMath::Atan2(Inland.Y, Inland.X)) : LastSafeYawDeg;
	PlaceAt(Back, YawDeg);
	HeroMovement->HoldStill(StandAfterRescueSec);
}

void AMurimHeroCharacter::FellOutOfWorld(const UDamageType&)
{
	ReturnToSafeGround();
}

void AMurimHeroCharacter::RememberSafeGround(double DeltaSeconds)
{
	SafeCheckSec += DeltaSeconds;
	if (SafeCheckSec < SafeCheckEverySec)
	{
		return;
	}
	SafeCheckSec = 0.0;
	if (!IsFirmHere())
	{
		bSafeCheckCacheValid = false;
		return;
	}
	const FVector Feet = GetFeetCm();
	const double FacingYawDeg = GetMotion().FacingYawDeg;
	if (bSafeCheckCacheValid && FVector::DistSquared(Feet, LastSafeCheckFeetCm) < FMath::Square(PoseDirtyMoveCm) &&
	    FMath::Abs(FMath::FindDeltaAngleDegrees(FacingYawDeg, LastSafeCheckYawDeg)) < PoseDirtyYawDeg)
	{
		return;
	}
	LastSafeCheckFeetCm = Feet;
	LastSafeCheckYawDeg = FacingYawDeg;
	bSafeCheckCacheValid = true;
	if (!HeroMovement->StandsOnLevelGround(WaterZCm + SafeAboveWaterCm))
	{
		return; // Never on a kerb, a tread or a sill
	}
	const bool bFar = FVector::DistSquared(Feet, LastSafeFeetCm) > FMath::Square(MostWayBackCm);
	if (bFar || HeroMovement->IsEdgeFar(WideRoomCm, SafeDropCm, WaterZCm + SafeAboveWaterCm))
	{
		LastSafeFeetCm = Feet;
		LastSafeYawDeg = FacingYawDeg;
	}
}

bool AMurimHeroCharacter::IsFirmHere() const
{
	const FVector Feet = GetFeetCm();
	const FHitResult& Floor = HeroMovement->CurrentFloor.HitResult;
	const EMurimHeroSurface Surface = FMurimHeroSurface::Classify(Floor.GetComponent());
	const AActor* Ground = Floor.GetActor();
	return HeroMovement->IsMovingOnGround() && HeroMovement->CurrentFloor.IsWalkableFloor() &&
	       (Surface == EMurimHeroSurface::Structure || Surface == EMurimHeroSurface::Other) &&
	       !(Ground && (Ground->IsA<AMurimDoorActor>() || Ground->IsA<AMurimBerthActor>())) &&
	       PlayableBounds.ExpandBy(-SafeInsideEdgeCm).IsInside(FVector2D(Feet));
}

// --- Doors ---------------------------------------------------------------------------------------------------------

FMurimDoorBody AMurimHeroCharacter::GetDoorBody() const
{
	return FMurimDoorBody{GetFeetCm(), GetCapsuleComponent()->GetScaledCapsuleRadius(),
	                      2.0 * GetCapsuleComponent()->GetScaledCapsuleHalfHeight()};
}

bool AMurimHeroCharacter::ShouldRefreshDoorTarget(double ReachCm, bool bMoving) const
{
	if (!bDoorTargetCacheValid)
	{
		return true;
	}
	if (AMurimDoorActor* Door = DoorActor.Get())
	{
		const FMurimDoorStateModel& State = Door->GetDoorModel();
		if (State.IsMoving() || DoorTarget.bIsAnimating || State.GetTargetState() != DoorTarget.TargetState)
		{
			return true;
		}
	}
	else if (DoorTarget.bHasTarget)
	{
		return true;
	}
	const FMurimHeroMotion& Motion = GetMotion();
	const double CameraYawDeg = HeroCamera->GetPose().YawDeg;
	return FVector::DistSquared(GetFeetCm(), LastDoorCheckFeetCm) >= FMath::Square(PoseDirtyMoveCm) ||
	       FMath::Abs(FMath::FindDeltaAngleDegrees(CameraYawDeg, LastDoorCheckCameraYawDeg)) >= PoseDirtyYawDeg ||
	       FMath::Abs(FMath::FindDeltaAngleDegrees(Motion.FacingYawDeg, LastDoorCheckFacingYawDeg)) >=
	           PoseDirtyYawDeg ||
	       FMath::Abs(ReachCm - LastDoorCheckReachCm) >= PoseDirtyMoveCm || bMoving != bLastDoorCheckMoving;
}

void AMurimHeroCharacter::SyncDoorProximityCache(const UMurimDoorRegistrySubsystem& Registry)
{
	CachedDoors.Reset();
	const TArray<AMurimDoorActor*> Registered = Registry.GetRegisteredDoors();
	CachedDoors.Reserve(Registered.Num());
	for (AMurimDoorActor* Door : Registered)
	{
		if (Door)
		{
			CachedDoors.Add(Door);
		}
	}
	CachedDoorRegistryCount = Registry.GetDoorCount();
	bDoorFreeBubbleValid = false;
}

bool AMurimHeroCharacter::ScanCachedDoors(const FVector& FeetCm, double ProximitySqCm, double& OutMinDistSq,
                                          bool& bOutHadStale) const
{
	OutMinDistSq = TNumericLimits<double>::Max();
	bOutHadStale = false;
	for (const TWeakObjectPtr<AMurimDoorActor>& WeakDoor : CachedDoors)
	{
		const AMurimDoorActor* Door = WeakDoor.Get();
		if (!Door)
		{
			bOutHadStale = true;
			continue;
		}
		const double DistSq = FVector::DistSquared(FeetCm, Door->GetActorLocation());
		if (DistSq <= ProximitySqCm)
		{
			return true;
		}
		OutMinDistSq = FMath::Min(OutMinDistSq, DistSq);
	}
	return false;
}

bool AMurimHeroCharacter::HasDoorWithinReach(const FVector& FeetCm, double ReachCm, bool bForce)
{
	UWorld* World = GetWorld();
	const UMurimDoorRegistrySubsystem* Registry = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	if (!Registry)
	{
		return true;
	}
	const int32 DoorCount = Registry->GetDoorCount();
	if (DoorCount == 0)
	{
		CachedDoorRegistryCount = 0;
		CachedDoors.Reset();
		bDoorFreeBubbleValid = false;
		return false;
	}
	const double ProximityCm = ReachCm + DoorProximityPaddingCm;
	const bool bCanUseBubble = !bForce && DoorCount == CachedDoorRegistryCount && bDoorFreeBubbleValid && !DoorTarget.bHasTarget;
	if (bCanUseBubble && FVector::Dist(FeetCm, DoorFreeAnchorCm) + ProximityCm < DoorFreeMinDistCm)
	{
		return false;
	}
	if (bForce || DoorCount != CachedDoorRegistryCount)
	{
		SyncDoorProximityCache(*Registry);
	}
	double MinDistSq = TNumericLimits<double>::Max();
	bool bHadStale = false;
	if (ScanCachedDoors(FeetCm, ProximityCm * ProximityCm, MinDistSq, bHadStale))
	{
		bDoorFreeBubbleValid = false;
		return true;
	}
	if (bHadStale)
	{
		SyncDoorProximityCache(*Registry);
		return true;
	}
	if (DoorCount >= DoorBubbleMinCount && MinDistSq < TNumericLimits<double>::Max())
	{
		const double NearestDistCm = FMath::Sqrt(MinDistSq);
		DoorFreeAnchorCm = FeetCm;
		DoorFreeMinDistCm = NearestDistCm;
		bDoorFreeBubbleValid = NearestDistCm > ProximityCm + 1.0;
	}
	return false;
}

/** Follows the way the hero runs, or where the player looks when standing, then the other of the two. */
void AMurimHeroCharacter::RefreshDoorTarget(bool bForce)
{
	const FMurimHeroMotion& Motion = GetMotion();
	const double Reach =
	    FMath::Max(HeroMovement->GetHeroConfig().DoorReachCm,
	               Motion.SpeedCmPerSec * SlowestDoorSec + 2.0 * GetCapsuleComponent()->GetScaledCapsuleRadius());
	const bool bMoving = Motion.SpeedCmPerSec > MovingCmPerSec;
	if (!bForce && !ShouldRefreshDoorTarget(Reach, bMoving))
	{
		return;
	}
	const double CameraYawDeg = HeroCamera->GetPose().YawDeg;
	LastDoorCheckFeetCm = GetFeetCm();
	LastDoorCheckCameraYawDeg = CameraYawDeg;
	LastDoorCheckFacingYawDeg = Motion.FacingYawDeg;
	LastDoorCheckReachCm = Reach;
	bLastDoorCheckMoving = bMoving;
	bDoorTargetCacheValid = true;
	if (!HasDoorWithinReach(LastDoorCheckFeetCm, Reach, bForce))
	{
		ShowDoorTarget(nullptr);
		return;
	}
	const FVector2D Look = DirectionOf(CameraYawDeg);
	const FVector2D Facing = DirectionOf(Motion.FacingYawDeg);
	const FVector2D Ways[] = {bMoving ? Facing : Look, bMoving ? Look : Facing};
	for (const double Radius : {0.0, DoorSweepCm})
	{
		for (const FVector2D& Way : Ways)
		{
			if (AMurimDoorActor* Door = TraceDoor(Way, Reach, Radius))
			{
				ShowDoorTarget(Door);
				return;
			}
		}
	}
	ShowDoorTarget(nullptr);
}

/** The inspection camera's two traces, from the chest: the door's own hit box, then anything solid in front of it. */
AMurimDoorActor* AMurimHeroCharacter::TraceDoor(const FVector2D& Direction, double ReachCm, double RadiusCm) const
{
	const UWorld* World = GetWorld();
	const FVector Chest = GetFeetCm() + FVector(0.0, 0.0, ChestCm);
	const FVector End = Chest + FVector(Direction * ReachCm, 0.0);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroDoorTrace), false, this);
	FHitResult DoorHit;
	const bool bHit =
	    RadiusCm > 0.0 ? World->SweepSingleByChannel(DoorHit, Chest, End, FQuat::Identity, ECC_MurimInteractable,
	                                                 FCollisionShape::MakeSphere(static_cast<float>(RadiusCm)), Params)
	                   : World->LineTraceSingleByChannel(DoorHit, Chest, End, ECC_MurimInteractable, Params);
	AMurimDoorActor* Door = bHit ? Cast<AMurimDoorActor>(DoorHit.GetActor()) : nullptr;
	if (!Door || Door->ActorHasTag(MurimSceneTags::OpenStorefront))
	{
		return nullptr;
	}
	const UMurimDoorRegistrySubsystem* Registry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
	if (Registry && Registry->IsOpenStorefrontAperture(Door))
	{
		return nullptr;
	}
	if (DoorHit.bStartPenetrating)
	{
		return Door; // Standing in the doorway
	}
	const FVector ToDoor = DoorHit.ImpactPoint - Chest;
	FHitResult Solid;
	if (World->LineTraceSingleByChannel(Solid, Chest, DoorHit.ImpactPoint + ToDoor.GetSafeNormal() * 2.0,
	                                    ECC_Visibility, Params) &&
	    Solid.GetActor() != Door && Solid.Distance + 5.0 < ToDoor.Size())
	{
		return nullptr;
	}
	return Door;
}

void AMurimHeroCharacter::ShowDoorTarget(AMurimDoorActor* Door)
{
	const bool bSame = Door == DoorActor.Get() && DoorTarget.bHasTarget == (Door != nullptr);
	if (!Door)
	{
		if (!bSame)
		{
			DoorActor.Reset();
			DoorTarget = FMurimDoorTargetInfo{};
		}
		return;
	}
	const FMurimDoorStateModel& State = Door->GetDoorModel();
	DoorTarget.bIsAnimating = State.IsMoving();
	if (bSame && DoorTarget.TargetState == State.GetTargetState())
	{
		return; // The words only change with the door or its state
	}
	DoorActor = Door;
	DoorTarget.bHasTarget = true;
	DoorTarget.DoorId = Door->GetDoorId();
	DoorTarget.TargetState = State.GetTargetState();
	DoorTarget.PromptVerb = Door->GetPromptVerb();
}

bool AMurimHeroCharacter::InteractWithDoor()
{
	if (bSimulationPaused)
	{
		return false;
	}
	RefreshDoorTarget(true);
	AMurimDoorActor* Door = DoorActor.Get();
	if (!Door)
	{
		return false;
	}
	Door->ToggleDoor();
	ShowDoorTarget(Door);
	return true;
}

// --- The rest ------------------------------------------------------------------------------------------------------

void AMurimHeroCharacter::SetIntent(const FMurimHeroIntent& Intent)
{
	if (!bSimulationPaused)
	{
		HeroMovement->SetIntent(Intent);
	}
}

void AMurimHeroCharacter::SetSimulationPaused(bool bPaused)
{
	if (bSimulationPaused == bPaused)
	{
		return;
	}
	// Body, pose and camera all run on this actor's clock, so nothing is lost or made up while it stands still.
	bSimulationPaused = bPaused;
	CustomTimeDilation = bPaused ? 0.0f : 1.0f;
}

const FMurimHeroMotion& AMurimHeroCharacter::GetMotion() const
{
	return HeroMovement->GetMotion();
}

UMurimHeroAnimInstance* AMurimHeroCharacter::GetHeroAnim() const
{
	return Cast<UMurimHeroAnimInstance>(GetMesh()->GetAnimInstance());
}
