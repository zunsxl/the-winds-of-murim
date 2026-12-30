#include "Residents/MurimResidentAnimProxy.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "BoneContainer.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Residents/MurimResidentMaterial.h"

namespace
{
const TCHAR* const NeckChain[] = {TEXT("neck_01"), TEXT("neck_02"), TEXT("head")};
constexpr double NeckShares[] = {0.26, 0.30, 0.44}; // As in the acting clips, without the chest

/**
 * One shape is always in use, by far less than anybody can see. The engine makes a mesh's shape buffers when the first
 * shape is used. If the render thread is still busy with an earlier update of that mesh, it takes the new buffer for a
 * written one and stops at an assertion a few frames later (FMorphVertexBufferPool, UE 5.8).
 */
constexpr double LeastWeight = 1.0e-4;

constexpr float ShutStep = 0.01f;

void SampleBody(FPoseContext& Output, const UAnimSequence& Clip, double Seconds)
{
	FAnimationPoseData Data(Output);
	Clip.GetAnimationPose(Data, FAnimExtractContext(Seconds, false, FDeltaTimeRecord(), true));
	Output.Curve.Empty(); // The face belongs to the model alone
}

/** The face shapes that this pose drives, for the person's left and right. */
struct FFaceShapes
{
	FName In;
	FName Out;
	FName Up;
	FName Down;
	FName Blink;
};

const FFaceShapes LeftShapes{TEXT("eyeLookInLeft"), TEXT("eyeLookOutLeft"), TEXT("eyeLookUpLeft"),
                             TEXT("eyeLookDownLeft"), TEXT("eyeBlinkLeft")};
const FFaceShapes RightShapes{TEXT("eyeLookInRight"), TEXT("eyeLookOutRight"), TEXT("eyeLookUpRight"),
                              TEXT("eyeLookDownRight"), TEXT("eyeBlinkRight")};

/** The mesh faces +Y. In body space the way ahead is +X. */
const FQuat BodyToMesh(FRotator(0.0, 90.0, 0.0));

FMurimVec3 ToCore(const FVector& V)
{
	return FMurimVec3{V.X, V.Y, V.Z};
}

void ShowEye(USkeletalMeshComponent& Mesh, const FFaceShapes& Shapes, const FMurimResidentLookWeights& Look,
             double Blink)
{
	Mesh.SetMorphTarget(Shapes.In, static_cast<float>(FMath::Max(Look.In, LeastWeight)));
	Mesh.SetMorphTarget(Shapes.Out, static_cast<float>(Look.Out));
	Mesh.SetMorphTarget(Shapes.Up, static_cast<float>(Look.Up));
	Mesh.SetMorphTarget(Shapes.Down, static_cast<float>(Look.Down));
	Mesh.SetMorphTarget(Shapes.Blink, static_cast<float>(MurimResidentEyes::LidWeight(Blink)));
}

/** The film on the eye fades with the lid. Small steps are left out, but fully open and fully shut always arrive. */
void ShowShut(USkeletalMeshComponent& Mesh, double Blink)
{
	const TArray<float>& Slots = Mesh.GetCustomPrimitiveData().Data;
	const float Shown = Slots.IsValidIndex(MurimResidentMaterial::ShutSlot) ? Slots[MurimResidentMaterial::ShutSlot] : 0.0f;
	const float Now = static_cast<float>(Blink);
	const bool bEnd = Now == 0.0f || Now == 1.0f;
	if (FMath::Abs(Now - Shown) > ShutStep || (bEnd && Now != Shown))
	{
		Mesh.SetCustomPrimitiveDataFloat(MurimResidentMaterial::ShutSlot, Now);
	}
}
} // namespace

bool FMurimResidentAnimProxy::Prepare(const USkeletalMesh& Mesh, const FMurimResidentEyes& InEyes,
                                      const UAnimSequence* InStance, const UAnimSequence* InWalk)
{
	Stance = InStance;
	Walk = InWalk;
	Limits = InEyes.Look;
	LeftBindCm = FVector(InEyes.LeftCm.X, InEyes.LeftCm.Y, InEyes.LeftCm.Z);
	RightBindCm = FVector(InEyes.RightCm.X, InEyes.RightCm.Y, InEyes.RightCm.Z);
	Face = FMurimResidentFace{};
	const FReferenceSkeleton& Joints = Mesh.GetRefSkeleton();
	for (int32 Link = 0; Link < ChainLength; ++Link)
	{
		Chain[Link] = Joints.FindBoneIndex(NeckChain[Link]);
	}
	const int32 Head = Chain[ChainLength - 1];
	if (Head == INDEX_NONE)
	{
		return false;
	}
	FTransform Bind = Joints.GetRefBonePose()[Head];
	for (int32 Bone = Joints.GetParentIndex(Head); Bone != INDEX_NONE; Bone = Joints.GetParentIndex(Bone))
	{
		Bind = Bind * Joints.GetRefBonePose()[Bone];
	}
	HeadUnbind = Bind.Inverse();
	Face.StanceMiddleCm = 0.5 * (LeftBindCm + RightBindCm);
	return true;
}

void FMurimResidentAnimProxy::KeepShapesInUse(USkeletalMeshComponent& Mesh)
{
	ShowEye(Mesh, LeftShapes, FMurimResidentLookWeights{}, 0.0);
	ShowEye(Mesh, RightShapes, FMurimResidentLookWeights{}, 0.0);
}

FTransform FMurimResidentAnimProxy::ComponentOf(const FCompactPose& Pose, FCompactPoseBoneIndex Bone) const
{
	FTransform Out = Pose[Bone];
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (FCompactPoseBoneIndex Up = Bones.GetParentBoneIndex(Bone); Up.IsValid(); Up = Bones.GetParentBoneIndex(Up))
	{
		Out = Out * Pose[Up];
	}
	return Out;
}

FQuat FMurimResidentAnimProxy::TurnFor(double StanceYawDeg, double StancePitchDeg, const FMurimResidentGazePose& Gaze)
{
	const FQuat From = FRotator(StancePitchDeg, StanceYawDeg, 0.0).Quaternion();
	const FQuat To = FRotator(StancePitchDeg + Gaze.HeadPitchDeg, StanceYawDeg + Gaze.HeadYawDeg, 0.0).Quaternion();
	return (BodyToMesh * To * From.Inverse() * BodyToMesh.Inverse()).GetNormalized();
}

/** Where the clip alone leaves the face. The model needs it to know how far the head has to go. */
void FMurimResidentAnimProxy::ReadStance(const FTransform& Head)
{
	const FTransform Carried = HeadUnbind * Head;
	const FVector Ahead = BodyToMesh.UnrotateVector(Carried.GetRotation().RotateVector(FVector::YAxisVector));
	const FRotator Way = Ahead.Rotation();
	Face.StanceYawDeg = Way.Yaw;
	Face.StancePitchDeg = Way.Pitch;
	Face.StanceMiddleCm = 0.5 * (Carried.TransformPosition(LeftBindCm) + Carried.TransformPosition(RightBindCm));
}

/** Spreads the turn over neck and head. Every joint keeps its place on the one below, so nothing else moves. */
void FMurimResidentAnimProxy::TurnHead(FCompactPose& Pose) const
{
	const FQuat Whole = TurnFor(Face.StanceYawDeg, Face.StancePitchDeg, Gaze);
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	double Share = 0.0;
	for (int32 Link = 0; Link < ChainLength; ++Link)
	{
		Share += NeckShares[Link]; // A joint that is missing leaves its part to the next one up
		const FCompactPoseBoneIndex Bone =
		    Chain[Link] == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE)
		                              : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Chain[Link]));
		if (!Bone.IsValid())
		{
			continue;
		}
		const FCompactPoseBoneIndex Below = Bones.GetParentBoneIndex(Bone);
		const FQuat Under = Below.IsValid() ? ComponentOf(Pose, Below).GetRotation() : FQuat::Identity;
		const FQuat Turn = FQuat::Slerp(FQuat::Identity, Whole, Share);
		Pose[Bone].SetRotation((Under.Inverse() * Turn * Under * Pose[Bone].GetRotation()).GetNormalized());
		Share = 0.0;
	}
}

/** The place was chosen from the stance. The eyes aim at it from where the finished head has carried them. */
void FMurimResidentAnimProxy::AimEyes(const FTransform& Head)
{
	const FTransform Carried = HeadUnbind * Head;
	const FQuat Turn = Carried.GetRotation();
	const FVector Way = BodyToMesh.RotateVector(FRotator(Gaze.LookPitchDeg, Gaze.LookYawDeg, 0.0).Vector());
	Face.HeadTurn = Turn;
	Face.PlaceCm = Face.StanceMiddleCm + Way * Gaze.FocusCm;
	Face.LeftEyeCm = Carried.TransformPosition(LeftBindCm);
	Face.RightEyeCm = Carried.TransformPosition(RightBindCm);
	FMurimResidentHeadFrame Frame;
	Frame.Forward = ToCore(Turn.RotateVector(FVector::YAxisVector));
	Frame.Right = ToCore(Turn.RotateVector(-FVector::XAxisVector));
	Frame.Up = ToCore(Turn.RotateVector(FVector::ZAxisVector));
	Frame.LeftEyeCm = ToCore(Face.LeftEyeCm);
	Frame.RightEyeCm = ToCore(Face.RightEyeCm);
	Face.Eyes = MurimResidentEyes::Aim(Frame, Limits, ToCore(Face.PlaceCm));
	Face.LeftLook = MurimResidentEyes::WeightsFor(Face.Eyes.Left, true, Limits);
	Face.RightLook = MurimResidentEyes::WeightsFor(Face.Eyes.Right, false, Limits);
	Face.Blink = Gaze.Blink;
	Face.bPosed = true;
}

bool FMurimResidentAnimProxy::Evaluate(FPoseContext& Output)
{
	Output.ResetToRefPose();
	if (Walk && WalkWeight == 1.0)
	{
		SampleBody(Output, *Walk, WalkPhase * Walk->GetPlayLength());
	}
	else if (Stance)
	{
		SampleBody(Output, *Stance, StanceSec);
		if (Walk && WalkWeight > 0.0)
		{
			FPoseContext Step(Output);
			Step.ResetToRefPose();
			SampleBody(Step, *Walk, WalkPhase * Walk->GetPlayLength());
			for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
			{
				Output.Pose[Bone].BlendWith(Step.Pose[Bone], WalkWeight);
			}
		}
	}
	const int32 HeadJoint = Chain[ChainLength - 1];
	const FCompactPoseBoneIndex Head =
	    HeadJoint == INDEX_NONE
	        ? FCompactPoseBoneIndex(INDEX_NONE)
	        : Output.Pose.GetBoneContainer().MakeCompactPoseIndex(FMeshPoseBoneIndex(HeadJoint));
	if (Head.IsValid())
	{
		ReadStance(ComponentOf(Output.Pose, Head));
		TurnHead(Output.Pose);
		AimEyes(ComponentOf(Output.Pose, Head));
	}
	return true;
}

void FMurimResidentAnimProxy::PostUpdate(UAnimInstance* InAnimInstance) const
{
	FAnimInstanceProxy::PostUpdate(InAnimInstance);
	USkeletalMeshComponent* Mesh = InAnimInstance ? InAnimInstance->GetSkelMeshComponent() : nullptr;
	if (Mesh && Face.bPosed)
	{
		ShowEye(*Mesh, LeftShapes, Face.LeftLook, Face.Blink);
		ShowEye(*Mesh, RightShapes, Face.RightLook, Face.Blink);
		// The far mesh has no closing lid. Keep both its skin and its eye film in the open pose.
		const int32 Level = Mesh->GetPredictedLODLevel();
		ShowShut(*Mesh, Level < 2 ? Face.Blink : 0.0);
		// Let the surface take over missing stitch work and plate relief only on the reduced meshes.
		const TArray<float>& Slots = Mesh->GetCustomPrimitiveData().Data;
		const float Shown = Slots.IsValidIndex(MurimResidentMaterial::GarmentSlot) ? Slots[MurimResidentMaterial::GarmentSlot] : 0.0f;
		if (Shown != static_cast<float>(Level))
		{
			Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::GarmentSlot, static_cast<float>(Level));
		}
	}
}
