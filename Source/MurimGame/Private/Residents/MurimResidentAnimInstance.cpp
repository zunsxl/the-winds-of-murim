#include "Residents/MurimResidentAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Hero/MurimHeroCharacter.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimProxy.h"
#include "Residents/MurimResidentMoveData.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentProbe.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentMaterial.h"
#include "Residents/MurimResidentSubsystem.h"

namespace
{
constexpr double DropOffSec = 1.2; // Lids and neck, on falling asleep
constexpr double WakeSec = 0.4;
constexpr double DeliveredStepSec = 0.30;
constexpr double SlimSec = 0.2;
constexpr float CatchUpSec = 1.0f / 120.0f;

/** The approved stance and walk are drawn as they were delivered. The surfaces help only where a body bends further. */
bool IsDelivered(EMurimResidentMove Move)
{
	return Move == EMurimResidentMove::Idle || Move == EMurimResidentMove::Walk;
}

/** The in-place Walk of pose_clips.py has the left sole flat from 10% to 40% of the cycle. Measure inside
 * that interval, away from the heel and toe rolls. The backward travel along mesh +Y varies with each rig.
 */
double MeasureWalkCycle(const USkeletalMesh& Mesh, const UAnimSequence* Walk, const AMurimResidentActor* Person)
{
	if (!Walk || !Walk->GetSkeleton() || Walk->GetSkeleton() != Mesh.GetSkeleton() ||
	    Walk->GetPlayLength() <= UE_KINDA_SMALL_NUMBER)
	{
		return 0.0;
	}
	// A copy uses the same walk. Reuse the original's unscaled measurement even if the editor
	// finishes compressing the sequence between their arrivals. Each actor applies its own height.
	if (Person && Person->GetPopulationId() != Person->GetResident().Id && Person->GetWorld())
	{
		const auto* People = Person->GetWorld()->GetSubsystem<UMurimResidentSubsystem>();
		const auto* Original = People ? People->FindResident(Person->GetResident().Id) : nullptr;
		if (Original && Original->GetAnim() && Original->GetMesh()->GetSkeletalMeshAsset() == &Mesh)
		{
			return Original->GetAnim()->GetWalkCycleCm();
		}
	}
	const FReferenceSkeleton& Joints = Walk->GetSkeleton()->GetReferenceSkeleton();
	const int32 Ankle = Joints.FindBoneIndex(TEXT("foot_l"));
	const auto ForwardCm = [Walk, &Joints, Ankle](double Phase)
	{
		const FAnimExtractContext Sample(Phase * Walk->GetPlayLength());
		FVector Foot = FVector::ZeroVector;
		for (int32 Bone = Ankle; Bone != INDEX_NONE; Bone = Joints.GetParentIndex(Bone))
		{
			FTransform Local = Joints.GetRefBonePose()[Bone];
			Walk->GetBoneTransform(Local, FSkeletonPoseBoneIndex(Bone), Sample, false);
			Foot = Local.TransformPosition(Foot);
		}
		return Foot.Y;
	};
	constexpr double Start = 0.15;
	constexpr double End = 0.35;
	const double Cm = (ForwardCm(Start) - ForwardCm(End)) / (End - Start);
	return FMath::IsFinite(Cm) && Cm > UE_KINDA_SMALL_NUMBER ? Cm : 0.0;
}
} // namespace

UMurimResidentAnimInstance::UMurimResidentAnimInstance() : Player(MakeShared<FMurimResidentPlayer>()) {}

FAnimInstanceProxy* UMurimResidentAnimInstance::CreateAnimInstanceProxy()
{
	return new FMurimResidentAnimProxy(this);
}

void UMurimResidentAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UMurimResidentAnimInstance::Configure(const FMurimResidentEyes& Eyes, uint64 Seed, UAnimSequence* InStance,
                                           UAnimSequence* InWalk)
{
	USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const USkeletalMesh* Mesh = Component ? Component->GetSkeletalMeshAsset() : nullptr;
	const AMurimResidentActor* Person = Cast<AMurimResidentActor>(GetOwningActor());
	Clips.Reset();
	WalkCycleCm = Mesh ? MeasureWalkCycle(*Mesh, InWalk, Person) : 0.0;
	Model.Reset(Seed, Eyes.Look);
	LookAway();
	if (!Mesh)
	{
		return;
	}
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	if (!Proxy.Prepare(*Mesh, Eyes))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s has no head joint. It stands without turning its head."),
		       *Mesh->GetName());
	}
	FMurimResidentAnimProxy::KeepShapesInUse(*Component);
	FMurimResidentRig Rig;
	FMurimResidentClipSpec Gait = FMurimResidentMoveData::DeliveredWalk();
	if (InStance && Rig.Read(*Mesh, *InStance, Person ? Person->GetResident().Id : 0) && WalkCycleCm > 0.0)
	{
		const FReferenceSkeleton& Joints = InWalk->GetSkeleton()->GetReferenceSkeleton();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const int32 Foot = Joints.FindBoneIndex(Side == 0 ? TEXT("foot_l") : TEXT("foot_r"));
			const double Strikes = Gait.Plant[Side][0].From01 * InWalk->GetPlayLength();
			Rig.FitHeel(Side, FMurimResidentRig::SampleJoint(*InWalk, Foot, Strikes));
		}
	}
	Proxy.Rig = Rig;
	FMurimRng Rng(Seed ^ 0xB5EA7ULL);
	Clips.Add(InStance);
	Player->Configure(Rig, InStance, InStance ? Rng.NextDouble01() * InStance->GetPlayLength() : 0.0);
	if (WalkCycleCm > 0.0)
	{
		Gait.CycleCm = WalkCycleCm;
		AddClip(Gait, InWalk);
	}
}

bool UMurimResidentAnimInstance::AddClip(const FMurimResidentClipSpec& Spec, UAnimSequence* Clip)
{
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const USkeletalMesh* Mesh = Component ? Component->GetSkeletalMeshAsset() : nullptr;
	if (!Clip || !Mesh || Clip->GetSkeleton() != Mesh->GetSkeleton())
	{
		return false;
	}
	Clips.AddUnique(Clip);
	Player->SetClip(Spec, Clip);
	return true;
}

double UMurimResidentAnimInstance::GetCycleCm(EMurimResidentMove Gait) const
{
	const FMurimResidentClip* Clip = Player->Find(Gait);
	return Clip ? Clip->Spec.CycleCm : 0.0;
}

bool UMurimResidentAnimInstance::ReadHands(EMurimResidentMove Move, double Share01, FVector (&OutCm)[2]) const
{
	const FMurimResidentClip* Clip = Player->Find(Move);
	if (!Clip || !Clip->Sequence->GetSkeleton())
	{
		return false;
	}
	const FReferenceSkeleton& Joints = Clip->Sequence->GetSkeleton()->GetReferenceSkeleton();
	const TCHAR* const Names[2] = {TEXT("hand_l"), TEXT("hand_r")};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const int32 Hand = Joints.FindBoneIndex(Names[Side]);
		if (Hand == INDEX_NONE)
		{
			return false;
		}
		const FVector At =
		    FMurimResidentRig::SampleJoint(*Clip->Sequence, Hand, Share01 * Clip->LengthSec).GetLocation();
		OutCm[Side] = FVector(At.Y, -At.X, At.Z);
	}
	return true;
}

double UMurimResidentAnimInstance::GetReachCm(EMurimResidentMove Move, bool bLeft, double Share01, FVector& WristCm,
                                              double TurnDeg) const
{
	const FMurimResidentClip* Clip = Player->Find(Move);
	const USkeleton* Skeleton = Clip ? Clip->Sequence->GetSkeleton() : nullptr;
	if (!Skeleton)
	{
		return 0.0;
	}
	const TCHAR* const Names[2][3] = {{TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r")},
	                                  {TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l")}};
	FVector Joints[3];
	for (int32 Index = 0; Index < 3; ++Index)
	{
		const int32 Joint = Skeleton->GetReferenceSkeleton().FindBoneIndex(Names[bLeft ? 1 : 0][Index]);
		if (Joint == INDEX_NONE)
		{
			return 0.0;
		}
		Joints[Index] = FMurimResidentRig::SampleJoint(*Clip->Sequence, Joint, Share01 * Clip->LengthSec).GetLocation();
	}
	// The clips have the original height, and the look may have made this person a little taller or shorter.
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const double Scale = Component ? Component->GetRelativeScale3D().Z : 1.0;
	for (FVector& Joint : Joints)
	{
		Joint *= Scale;
	}
	constexpr double AlmostStraight = 0.97;
	const double Arm = AlmostStraight * (FVector::Dist(Joints[0], Joints[1]) + FVector::Dist(Joints[1], Joints[2]));
	constexpr double MostDown = 0.65; // Of the arm. Whoever has a high shoulder takes hold a little higher up
	WristCm.Z = FMath::Max(WristCm.Z, Joints[0].Z - MostDown * Arm);
	const double Down = Joints[0].Z - WristCm.Z;
	// The mesh faces +Y. A body turned to one side brings the other shoulder ahead.
	const FVector Shoulder = FRotator(0.0, TurnDeg, 0.0).RotateVector(FVector(Joints[0].Y, -Joints[0].X, 0.0));
	const double Aside = Shoulder.Y - WristCm.Y;
	const double Left = Arm * Arm - Down * Down - Aside * Aside;
	return Left > 0.0 ? Shoulder.X + FMath::Sqrt(Left) : OutOfReachCm;
}

bool UMurimResidentAnimInstance::ReadJoint(EMurimResidentMove Move, FName Name, double Share01, FTransform& Out) const
{
	const FMurimResidentClip* Clip = Player->Find(Move);
	const USkeleton* Skeleton = Clip ? Clip->Sequence->GetSkeleton() : nullptr;
	const int32 Joint = Skeleton ? Skeleton->GetReferenceSkeleton().FindBoneIndex(Name) : INDEX_NONE;
	if (Joint == INDEX_NONE)
	{
		return false;
	}
	Out = FMurimResidentRig::SampleJoint(*Clip->Sequence, Joint, Share01 * Clip->LengthSec);
	return true;
}

double UMurimResidentAnimInstance::GetPointingYawDeg(EMurimResidentMove Move) const
{
	FVector Hands[2];
	if (!ReadHands(Move, 0.5, Hands))
	{
		return 0.0;
	}
	const FVector& Far = Hands[0].SizeSquared2D() > Hands[1].SizeSquared2D() ? Hands[0] : Hands[1];
	return Far.Rotation().Yaw;
}

void UMurimResidentAnimInstance::ForgetClip(EMurimResidentMove Move)
{
	Player->ForgetClip(Move);
}

void UMurimResidentAnimInstance::ForgetClips()
{
	for (int32 Index = 0; Index < static_cast<int32>(EMurimResidentMove::Count); ++Index)
	{
		if (const EMurimResidentMove Move = static_cast<EMurimResidentMove>(Index); !IsDelivered(Move))
		{
			ForgetClip(Move);
		}
	}
}

double UMurimResidentAnimInstance::GetLengthSec(EMurimResidentMove Move) const
{
	return Player->LengthOf(Move);
}

void UMurimResidentAnimInstance::Play(EMurimResidentMove Move, double Seconds)
{
	auto& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	Proxy.Handoff = EMurimResidentMove::Idle;
	Proxy.EdgeSec = 0.0;
	Player->Play(Move, Seconds);
}

void UMurimResidentAnimInstance::CatchUp()
{
	USkeletalMeshComponent* Component = GetSkelMeshComponent();
	if (Component && Player->SkipToEnd())
	{
		Component->TickAnimation(CatchUpSec, false);
		Component->RefreshBoneTransforms();
	}
}

EMurimResidentMove UMurimResidentAnimInstance::GetMove() const
{
	return Player->GetMove();
}

void UMurimResidentAnimInstance::SkipTo(double Seconds)
{
	Player->SkipTo(Seconds);
}

bool UMurimResidentAnimInstance::IsBlending() const
{
	return Player->IsBlending();
}

void UMurimResidentAnimInstance::SetWalkingSpeed(double SpeedCmPerSec, double StrideShare)
{
	Player->SetSpeed(FMath::IsFinite(SpeedCmPerSec) && SpeedCmPerSec > 0.0 ? SpeedCmPerSec : 0.0, StrideShare);
}

void UMurimResidentAnimInstance::SetWayAhead(double InStopInCm, double InYawLeftDeg)
{
	StopInCm = InStopInCm;
	YawLeftDeg = InYawLeftDeg;
}

void UMurimResidentAnimInstance::SetStepSeconds(double Seconds)
{
	StepSec = FMath::Clamp(Seconds, 0.12, 1.0);
}

void UMurimResidentAnimInstance::SetSeatLift(double Cm)
{
	SeatLiftCm = Cm;
}

void UMurimResidentAnimInstance::SetMealTurn(double YawDeg)
{
	MealTurnDeg = FMath::Clamp(YawDeg, -38.0, 38.0);
}

void UMurimResidentAnimInstance::FitMeal(const FMurimMealReach& Reach)
{
	GetProxyOnGameThread<FMurimResidentAnimProxy>().Serving = Reach;
}

void UMurimResidentAnimInstance::FitBed(const FVector& BedHandCm)
{
	GetProxyOnGameThread<FMurimResidentAnimProxy>().BedHandCm = BedHandCm;
}

void UMurimResidentAnimInstance::SetLaneSeed(TOptional<uint64> Seed)
{
	Player->SetLaneSeed(Seed);
}

void UMurimResidentAnimInstance::PlantAtDestination()
{
	Player->PlantAtDestination();
}

void UMurimResidentAnimInstance::ReachFrom(EMurimResidentThing Thing, const FTransform& Place, const FTransform& InGrip)
{
	auto& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	Proxy.Handoff = Player->GetMove();
	const int32 Side = Thing == EMurimResidentThing::Bowl ? 0 : 1;
	Proxy.Stored[Side] = InGrip.Inverse() * Place;
	Proxy.ToJoint[Side] = InGrip.GetRotation().Inverse();
}

void UMurimResidentAnimInstance::SetHandoffTime(double SecondsFromEdge)
{
	Player->SetHandoffTime(SecondsFromEdge);
	GetProxyOnGameThread<FMurimResidentAnimProxy>().EdgeSec = SecondsFromEdge;
}

void UMurimResidentAnimInstance::FitBroom(const FQuat& InGrip, double Forward, double Upper, double Lower)
{
	auto& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	Proxy.BroomInGrip = InGrip;
	Proxy.BrushForward = Forward;
	Proxy.BrushRise[0] = Lower;
	Proxy.BrushRise[1] = Upper;
}

void UMurimResidentAnimInstance::FitHandwork(EMurimResidentFit Fit)
{
	Player->FitHandwork(Fit);
	if (Fit == EMurimResidentFit::Silk && GetSkelMeshComponent())
	{
		if (const auto* Mesh = GetSkelMeshComponent()->GetSkeletalMeshAsset())
		{
			GetProxyOnGameThread<FMurimResidentAnimProxy>().Rig.FitSilk(*Mesh);
		}
	}
}

void UMurimResidentAnimInstance::FitCrate(const FTransform& InGrip)
{
	Player->FitHandwork(EMurimResidentFit::Crate);
	auto& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	Proxy.CrateInGrip = InGrip;
	const auto* Clip = Player->Find(EMurimResidentMove::PutOn);
	const auto* Mesh = GetSkelMeshComponent() ? GetSkelMeshComponent()->GetSkeletalMeshAsset() : nullptr;
	if (Mesh && Clip && Clip->Sequence)
	{
		Proxy.Rig.FitCrate(*Mesh, *Clip->Sequence);
	}
}

void UMurimResidentAnimInstance::SetSway(const FVector& GoalCm, double Seconds)
{
	Player->SetSway(GoalCm, Seconds);
}

FVector UMurimResidentAnimInstance::GetSway() const
{
	return Player->GetSway();
}

void UMurimResidentAnimInstance::SetReach(const FMurimResidentReach& Reach)
{
	GetProxyOnGameThread<FMurimResidentAnimProxy>().Reach = Reach;
}

const FMurimResidentReach& UMurimResidentAnimInstance::GetReach() const
{
	return GetProxyOnGameThread<FMurimResidentAnimProxy>().Reach;
}

void UMurimResidentAnimInstance::ResetWalk()
{
	Player->Reset();
	ShowSlim(0.0);
	StopInCm = -1.0;
	YawLeftDeg = 0.0;
	DoorGlanceDeg = 0.0;
	SeatLiftCm = 0.0;
	StepSec = DeliveredStepSec;
	Asleep01 = 0.0;
	MealTurnDeg = 0.0;
	auto& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	Proxy.MealTurnDeg = 0.0;
	Proxy.Handoff = EMurimResidentMove::Idle;
	Proxy.Reach = FMurimResidentReach{};
}

bool UMurimResidentAnimInstance::IsStanding() const
{
	return Player->IsStanding();
}

void UMurimResidentAnimInstance::LookAt(const FVector& PlaceCm)
{
	LeaveHero();
	Target = PlaceCm;
}

void UMurimResidentAnimInstance::LookAtHero(const AMurimHeroCharacter& InHero)
{
	if (Hero.Get() == &InHero)
	{
		return;
	}
	LookAway();
	Hero = &InHero;
	if (USkeletalMeshComponent* Component = GetSkelMeshComponent())
	{
		Component->AddTickPrerequisiteComponent(InHero.GetMesh());
	}
}

void UMurimResidentAnimInstance::LookAway()
{
	LeaveHero();
	Target.Reset();
}

void UMurimResidentAnimInstance::LeaveHero()
{
	USkeletalMeshComponent* Component = GetSkelMeshComponent();
	if (const AMurimHeroCharacter* Left = Hero.Get(); Left && Component)
	{
		Component->RemoveTickPrerequisiteComponent(Left->GetMesh());
	}
	Hero.Reset();
}

bool UMurimResidentAnimInstance::CanLookAt(const FVector& PlaceCm) const
{
	const FMurimResidentFace& Face = GetFace();
	return Face.bPosed && Model.CanReach(ReadInput(Face, PlaceCm));
}

const FMurimResidentFace& UMurimResidentAnimInstance::GetFace() const
{
	return GetProxyOnGameThread<FMurimResidentAnimProxy>().GetFace();
}

const FMurimResidentGazePose& UMurimResidentAnimInstance::GetGaze() const
{
	return GetProxyOnGameThread<FMurimResidentAnimProxy>().Gaze;
}

/** The target from the point between the eyes as the stance holds it, in body space. */
FMurimResidentGazeInput UMurimResidentAnimInstance::ReadInput(const FMurimResidentFace& Face,
                                                              const TOptional<FVector>& PlaceCm) const
{
	FMurimResidentGazeInput Input;
	Input.StanceYawDeg = Face.StanceYawDeg;
	Input.StancePitchDeg = Face.StancePitchDeg;
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	if (Component && PlaceCm.IsSet() && Face.bPosed)
	{
		const FVector Way =
		    Component->GetComponentTransform().InverseTransformPosition(PlaceCm.GetValue()) - Face.StanceMiddleCm;
		const FRotator Aim = FVector(Way.Y, -Way.X, Way.Z).Rotation(); // The mesh faces +Y
		Input.bHasTarget = true;
		Input.TargetYawDeg = Aim.Yaw;
		Input.TargetPitchDeg = Aim.Pitch;
		Input.TargetCm = Way.Size();
	}
	return Input;
}

void UMurimResidentAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	const double Elapsed = FMath::Max(UnposedSec, static_cast<double>(DeltaSeconds));
	UnposedSec = 0.0;
	UnposedFrames = 0;
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	bool bBreathes = true;
#if !UE_BUILD_SHIPPING
	bBreathes = !MurimResidentDev::GetFace().bHold; // Pictures of a held face have to show the same body too
#endif
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const AActor* Owner = GetOwningActor();
	if (bBreathes && Component && Owner)
	{
		const bool bStood = IsStanding();
		FMurimResidentPlace Place;
		Place.FeetCm = Owner->GetActorLocation();
		Place.HeightScale = Component->GetRelativeScale3D().Z;
		Place.YawDeg = Component->GetComponentRotation().Yaw + 90.0; // The mesh faces +Y
		Place.StopInCm = StopInCm;
		Place.YawLeftDeg = YawLeftDeg;
		Place.StepSec = StepSec;
		Place.SeatLiftCm = SeatLiftCm;
		if (const auto* Resident = Cast<AMurimResidentActor>(Owner);
		    Resident && Resident->GetMoves().GetClip() == Player->GetMove())
		{
			Player->KeepTime(Resident->GetMoves().GetSeconds(), DeltaSeconds);
		}
		Player->Update(DeltaSeconds, Place, FMurimResidentProbe(*Owner));
		Proxy.Body = Player->GetOutcome();
		Proxy.Component = Component->GetComponentTransform();
		Proxy.MealTurnDeg = FMath::FInterpConstantTo(Proxy.MealTurnDeg, MealTurnDeg, Elapsed, 42.0);
		const double Way = IsDelivered(Player->GetMove()) ? -1.0 : 1.0;
		ShowSlim(FMath::Clamp(Slim01 + Way * DeltaSeconds / SlimSec, 0.0, 1.0));
		if (AMurimResidentActor* Person = Cast<AMurimResidentActor>(GetOwningActor());
		    Person && !bStood && IsStanding())
		{
			Person->RefreshSoleContact();
		}
	}
	StepFace(DeltaSeconds);
}

/** Trouser legs would come through a closed skirt in a crouch, and clothes through each other. In the stance nothing is
 * changed. */
void UMurimResidentAnimInstance::ShowSlim(double Share01)
{
	AMurimResidentActor* Person = Cast<AMurimResidentActor>(GetOwningActor());
	if (Person && Share01 != Slim01)
	{
		Person->ShowSurfaceHelp(static_cast<float>(FMath::SmoothStep(0.0, 1.0, Share01)));
	}
	Slim01 = Share01;
}

/** The mender and the drier watch the pot and the thread in their hands. Sample
 * the last evaluated pose, just like the eyes. Let the usual gaze model do the turn. */
void UMurimResidentAnimInstance::FollowHands(FMurimResidentGazeInput& Input, const FMurimResidentFace& Face) const
{
	const USkeletalMeshComponent* Mesh = GetSkelMeshComponent();
	if (!Mesh || !Face.bPosed)
	{
		return;
	}
	static const FName Left(TEXT("middle_03_l"));
	static const FName Right(TEXT("middle_03_r"));
	Input = ReadInput(Face, 0.5 * (Mesh->GetSocketLocation(Left) + Mesh->GetSocketLocation(Right)));
	// Look along the work even with the hands too close or low to focus on directly.
	const double Yaw = FMath::FindDeltaAngleDegrees(Input.StanceYawDeg, Input.TargetYawDeg);
	Input.TargetYawDeg = Input.StanceYawDeg + FMath::Clamp(Yaw, -14.0, 14.0);
	Input.TargetPitchDeg = FMath::Clamp(Input.TargetPitchDeg, Input.StancePitchDeg - 22.0, Input.StancePitchDeg + 12.0);
	Input.TargetCm = FMath::Max(Input.TargetCm, 60.0);
}

void UMurimResidentAnimInstance::StepFace(float DeltaSeconds)
{
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	const AMurimHeroCharacter* Seen = Hero.Get();
	FMurimResidentGazeInput Input =
	    ReadInput(Proxy.GetFace(), Seen ? TOptional<FVector>(UMurimResidentSubsystem::HeroEyesCm(*Seen)) : Target);
	// Navigation renews this cue only on the side step. Let the head settle as the shoulders turn.
	if (!Input.bHasTarget && DoorGlanceDeg != 0.0)
	{
		Input.bHasTarget = true;
		Input.TargetYawDeg = Input.StanceYawDeg + FMath::Clamp(DoorGlanceDeg, -36.0, 36.0);
		Input.TargetPitchDeg = Input.StancePitchDeg - 8.0;
		Input.TargetCm = 120.0;
	}
	DoorGlanceDeg = 0.0;
#if !UE_BUILD_SHIPPING
	if (const MurimResidentDev::FFace Held = MurimResidentDev::GetFace(); Held.bHold)
	{
		Input.TargetYawDeg = Held.LookYawDeg;
		Input.TargetPitchDeg = Held.LookPitchDeg;
		Input.TargetCm = 300.0;
		Proxy.Gaze = Model.Hold(Input, Held.Blink);
		return;
	}
#endif
	if (!Input.bHasTarget && Player->WatchesHands())
	{
		FollowHands(Input, Proxy.GetFace());
	}
	const bool bAsleep = Player->GetMove() == EMurimResidentMove::Sleep;
	Asleep01 = FMath::Clamp(Asleep01 + (bAsleep ? DeltaSeconds / DropOffSec : -DeltaSeconds / WakeSec), 0.0, 1.0);
	Input.bHasTarget &= Asleep01 == 0.0;
	Proxy.Gaze = Model.Step(DeltaSeconds, Input);
	if (Asleep01 > 0.0)
	{
		const double Shut = FMath::SmoothStep(0.0, 1.0, Asleep01);
		Proxy.Gaze.Blink = FMath::Max(Proxy.Gaze.Blink, Shut);
		Proxy.Gaze.HeadYawDeg *= 1.0 - Shut;
		Proxy.Gaze.HeadPitchDeg *= 1.0 - Shut;
	}
}
