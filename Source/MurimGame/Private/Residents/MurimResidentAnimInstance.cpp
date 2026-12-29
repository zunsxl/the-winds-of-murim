#include "Residents/MurimResidentAnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConstants.h"
#include "Engine/SkeletalMesh.h"
#include "Residents/MurimResidentAnimProxy.h"
#include "Residents/MurimResidentDev.h"

FAnimInstanceProxy* UMurimResidentAnimInstance::CreateAnimInstanceProxy()
{
	return new FMurimResidentAnimProxy(this);
}

void UMurimResidentAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete InProxy;
}

void UMurimResidentAnimInstance::Configure(const FMurimResidentEyes& Eyes, uint64 Seed, UAnimSequence* InStance)
{
	USkeletalMeshComponent* Component = GetSkelMeshComponent();
	const USkeletalMesh* Mesh = Component ? Component->GetSkeletalMeshAsset() : nullptr;
	Stance = InStance;
	Model.Reset(Seed, Eyes.Look);
	Target.Reset();
	if (!Mesh)
	{
		return;
	}
	FMurimResidentAnimProxy& Proxy = GetProxyOnGameThread<FMurimResidentAnimProxy>();
	if (!Proxy.Prepare(*Mesh, Eyes, Stance))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("%s has no head joint. It stands without turning its head."),
		       *Mesh->GetName());
	}
	FMurimResidentAnimProxy::KeepShapesInUse(*Component);
	FMurimRng Rng(Seed ^ 0xB5EA7ULL);
	Proxy.StanceSec = Stance ? Rng.NextDouble01() * Stance->GetPlayLength() : 0.0;
}

void UMurimResidentAnimInstance::LookAt(const FVector& PlaceCm)
{
	Target = PlaceCm;
}

void UMurimResidentAnimInstance::LookAway()
{
	Target.Reset();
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
FMurimResidentGazeInput UMurimResidentAnimInstance::ReadInput(const FMurimResidentFace& Face) const
{
	FMurimResidentGazeInput Input;
	Input.StanceYawDeg = Face.StanceYawDeg;
	Input.StancePitchDeg = Face.StancePitchDeg;
	const USkeletalMeshComponent* Component = GetSkelMeshComponent();
	if (Component && Target.IsSet() && Face.bPosed)
	{
		const FVector Way =
		    Component->GetComponentTransform().InverseTransformPosition(Target.GetValue()) - Face.StanceMiddleCm;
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
	const double Length = Stance ? Stance->GetPlayLength() : 0.0;
	if (Length > UE_KINDA_SMALL_NUMBER)
	{
		Proxy.StanceSec = FMath::Fmod(Proxy.StanceSec + DeltaSeconds, Length);
	}
	FMurimResidentGazeInput Input = ReadInput(Proxy.GetFace());
#if !UE_BUILD_SHIPPING
	const MurimResidentDev::FFace Held = MurimResidentDev::GetFace();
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
