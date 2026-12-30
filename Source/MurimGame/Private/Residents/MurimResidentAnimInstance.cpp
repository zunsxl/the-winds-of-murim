#include "Residents/MurimResidentAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Engine/SkeletalMesh.h"
#include "Hero/MurimHeroCharacter.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimProxy.h"
#include "Residents/MurimResidentDev.h"
#include "Residents/MurimResidentSubsystem.h"

namespace
{
constexpr double WalkBlendSec = 0.16;

/** The in-place Walk of pose_clips.py has the left sole flat from 10% to 40% of the cycle. Measure inside
 * that interval, away from the heel and toe rolls. The backward travel along mesh +Y varies with each rig.
 */
double MeasureWalkCycle(const USkeletalMesh& Mesh, const UAnimSequence* Walk)
{
	if (!Walk || !Walk->GetSkeleton() || Walk->GetSkeleton() != Mesh.GetSkeleton() ||
	    Walk->GetPlayLength() <= UE_KINDA_SMALL_NUMBER)
	{
		return 0.0;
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
	Stance = InStance;
	WalkCycleCm = Mesh ? MeasureWalkCycle(*Mesh, InWalk) : 0.0;
	Walk = WalkCycleCm > 0.0 ? InWalk : nullptr;
	CyclesPerSec = 0.0;
	WalkBlend = 0.0;
	Model.Reset(Seed, Eyes.Look);
	LookAway();
	if (!Mesh)
	{
		return;
	}
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	if (!Proxy.Prepare(*Mesh, Eyes, Stance, Walk))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s has no head joint. It stands without turning its head."),
		       *Mesh->GetName());
	}
	FMurimResidentAnimProxy::KeepShapesInUse(*Component);
	FMurimRng Rng(Seed ^ 0xB5EA7ULL);
	Proxy.StanceSec = Stance ? Rng.NextDouble01() * Stance->GetPlayLength() : 0.0;
	Proxy.WalkPhase = Rng.NextDouble01();
	Proxy.WalkWeight = 0.0;
}

void UMurimResidentAnimInstance::SetWalkingSpeed(double SpeedCmPerSec)
{
	CyclesPerSec = Walk && FMath::IsFinite(SpeedCmPerSec) && SpeedCmPerSec > 0.0 ? SpeedCmPerSec / WalkCycleCm : 0.0;
}

void UMurimResidentAnimInstance::ResetWalk()
{
	CyclesPerSec = 0.0;
	WalkBlend = 0.0;
	GetProxyOnGameThread<FMurimResidentAnimProxy>().WalkWeight = 0.0;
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
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	bool bBreathes = true;
#if !UE_BUILD_SHIPPING
	const MurimResidentDev::FFace Held = MurimResidentDev::GetFace();
	bBreathes = !Held.bHold; // Pictures of a held face have to show the same body too
#endif
	const double Length = Stance ? Stance->GetPlayLength() : 0.0;
	if (bBreathes && Length > UE_KINDA_SMALL_NUMBER)
	{
		Proxy.StanceSec = FMath::Fmod(Proxy.StanceSec + DeltaSeconds, Length);
	}
	if (bBreathes && !IsStanding())
	{
		// Distance drives the feet. Time brings them into and out of the stance, even after a sudden stop.
		Proxy.WalkPhase = FMath::Fmod(Proxy.WalkPhase + DeltaSeconds * CyclesPerSec, 1.0);
		const double BlendStep = DeltaSeconds / WalkBlendSec;
		WalkBlend = FMath::Clamp(WalkBlend + (CyclesPerSec > 0.0 ? BlendStep : -BlendStep), 0.0, 1.0);
		Proxy.WalkWeight = FMath::SmoothStep(0.0, 1.0, WalkBlend);
		if (IsStanding())
		{
			if (AMurimResidentActor* Person = Cast<AMurimResidentActor>(GetOwningActor()))
			{
				Person->RefreshSoleContact();
			}
		}
	}
	const AMurimHeroCharacter* Seen = Hero.Get();
	FMurimResidentGazeInput Input = ReadInput(
	    Proxy.GetFace(), Seen ? TOptional<FVector>(UMurimResidentSubsystem::HeroEyesCm(*Seen)) : Target);
#if !UE_BUILD_SHIPPING
	if (Held.bHold)
	{
		Input.TargetYawDeg = Held.LookYawDeg;
		Input.TargetPitchDeg = Held.LookPitchDeg;
		Input.TargetCm = 300.0;
		Proxy.Gaze = Model.Hold(Input, Held.Blink);
		return;
	}
#endif
	Proxy.Gaze = Model.Step(DeltaSeconds, Input);
}
