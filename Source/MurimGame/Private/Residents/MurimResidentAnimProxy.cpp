#include "Residents/MurimResidentAnimProxy.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "BoneContainer.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentMaterial.h"

namespace
{
const TCHAR* const NeckChain[] = {TEXT("neck_01"), TEXT("neck_02"), TEXT("head")};
const TCHAR* const SpineChain[] = {TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03"), TEXT("spine_04"),
                                   TEXT("spine_05")};
// Nothing is weighted to these. They carry things, so half of one clip and half of another would let a thing float.
const TCHAR* const SpareNames[] = {TEXT("ik_hand_root"), TEXT("ik_hand_gun"), TEXT("ik_hand_l"), TEXT("ik_hand_r"),
                                   TEXT("interaction")};
constexpr double NeckShares[] = {0.26, 0.30, 0.44}; // As in the acting clips, without the chest

/**
 * One shape is always in use, by far less than anybody can see. The engine makes a mesh's shape buffers when the first
 * shape is used. If the render thread is still busy with an earlier update of that mesh, it takes the new buffer for a
 * written one and stops at an assertion a few frames later (FMorphVertexBufferPool, UE 5.8).
 */
constexpr double LeastWeight = 1.0e-4;

constexpr float ShutStep = 0.01f;

/** The twigs are cut on a slant. Sample the rim of SM_SJ2_Broom in cm from the upper grip. */
double BrushHeight(const FTransform& Grip, const FQuat& InGrip)
{
	static const FVector Tips[] = {{-13.86, 0.10, -132.93}, {-13.00, 2.19, -133.70}, {-8.45, 4.62, -135.90},
	                               {-0.89, 5.61, -136.22},  {3.78, 5.10, -136.09},   {8.62, 4.52, -135.74},
	                               {14.84, -1.24, -131.40}, {-2.69, -6.42, -128.11}};
	double Bottom = MAX_dbl;
	for (const FVector& Tip : Tips)
	{
		Bottom = FMath::Min(Bottom, Grip.TransformPosition(InGrip.RotateVector(Tip)).Z);
	}
	return Bottom;
}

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
	const float Shown =
	    Slots.IsValidIndex(MurimResidentMaterial::ShutSlot) ? Slots[MurimResidentMaterial::ShutSlot] : 0.0f;
	const float Now = static_cast<float>(Blink);
	const bool bEnd = Now == 0.0f || Now == 1.0f;
	if (FMath::Abs(Now - Shown) > ShutStep || (bEnd && Now != Shown))
	{
		Mesh.SetCustomPrimitiveDataFloat(MurimResidentMaterial::ShutSlot, Now);
	}
}
} // namespace

bool FMurimResidentAnimProxy::Prepare(const USkeletalMesh& Mesh, const FMurimResidentEyes& InEyes)
{
	Limits = InEyes.Look;
	LeftBindCm = FVector(InEyes.LeftCm.X, InEyes.LeftCm.Y, InEyes.LeftCm.Z);
	RightBindCm = FVector(InEyes.RightCm.X, InEyes.RightCm.Y, InEyes.RightCm.Z);
	Face = FMurimResidentFace{};
	const FReferenceSkeleton& Joints = Mesh.GetRefSkeleton();
	for (int32 Link = 0; Link < UE_ARRAY_COUNT(Spine); ++Link)
	{
		Spine[Link] = Joints.FindBoneIndex(SpineChain[Link]);
	}
	for (int32 Link = 0; Link < ChainLength; ++Link)
	{
		Chain[Link] = Joints.FindBoneIndex(NeckChain[Link]);
	}
	for (int32 Index = 0; Index < SpareCount; ++Index)
	{
		Spares[Index] = Joints.FindBoneIndex(SpareNames[Index]);
	}
	const int32 Head = Chain[ChainLength - 1];
	if (Head == INDEX_NONE)
	{
		return false;
	}
	const auto Bind = [&Joints](int32 Start)
	{
		FTransform At = FTransform::Identity;
		for (int32 Bone = Start; Bone != INDEX_NONE; Bone = Joints.GetParentIndex(Bone))
		{
			At = At * Joints.GetRefBonePose()[Bone];
		}
		return At;
	};
	HeadUnbind = Bind(Head).Inverse();
	Worn[0] = Joints.FindBoneIndex(TEXT("hand_l"));
	Worn[1] = Joints.FindBoneIndex(TEXT("hand_r"));
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Worn); ++Index)
	{
		InGrip[Index] = Bind(Spares[2 + Index]).GetRelativeTransform(Bind(Worn[Index]));
	}
	Face.StanceMiddleCm = 0.5 * (LeftBindCm + RightBindCm);
	return true;
}

void FMurimResidentAnimProxy::KeepShapesInUse(USkeletalMeshComponent& Mesh)
{
	ShowEye(Mesh, LeftShapes, FMurimResidentLookWeights{}, 0.0);
	ShowEye(Mesh, RightShapes, FMurimResidentLookWeights{}, 0.0);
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
	FQuat Whole = TurnFor(Face.StanceYawDeg, Face.StancePitchDeg, Gaze);
	if (Body.LookAhead < 1.0)
	{
		// The bent head looks almost straight down at the tool. Yaw is undefined there.
		Whole = FQuat::Slerp(FQuat::Identity, Whole, Body.LookAhead);
	}
	if (Body.PackPhase >= 0.0)
	{
		// Look to the rope before reaching. The head leads the shoulders on the way up too.
		const double Frame = 80.0 * Body.PackPhase;
		const double Look = FMath::SmoothStep(0.0, 12.0, Frame) * (1.0 - FMath::SmoothStep(35.0, 49.0, Frame));
		Whole = FRotator(0.0, -18.0 * Look, -9.0 * Look).Quaternion() * Whole;
	}
	if (Body.OnBolster > 0.0)
	{
		// Ease the chin up and roll onto the side of the headcloth.
		const FVector Rest = FVector(28, -23, 0) * FMath::DegreesToRadians(Body.OnBolster);
		Whole = FQuat::MakeFromRotationVector(Rest) * Whole;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	double Share = 0.0;
	for (int32 Link = 0; Link < ChainLength; ++Link)
	{
		Share += NeckShares[Link]; // A joint that is missing leaves its part to the next one up
		const FCompactPoseBoneIndex Bone = Chain[Link] == INDEX_NONE
		                                       ? FCompactPoseBoneIndex(INDEX_NONE)
		                                       : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Chain[Link]));
		if (!Bone.IsValid())
		{
			continue;
		}
		const FCompactPoseBoneIndex Below = Bones.GetParentBoneIndex(Bone);
		const FQuat Under =
		    Below.IsValid() ? FMurimResidentRig::ComponentOf(Pose, Below).GetRotation() : FQuat::Identity;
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

void FMurimResidentAnimProxy::TakeSpares(FCompactPose& Pose, const FCompactPose& Top) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (const int32 Joint : Spares)
	{
		const FCompactPoseBoneIndex Bone = Joint == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE)
		                                                       : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Joint));
		if (Bone.IsValid())
		{
			Pose[Bone] = Top[Bone];
		}
	}
}

/** Every layer lies over the ones before it. */
void FMurimResidentAnimProxy::PoseBody(FPoseContext& Output) const
{
	int32 First = Body.Layers.Num() - 1;
	while (First > 0 && Body.Layers[First].Weight < 1.0)
	{
		--First;
	}
	for (int32 Index = FMath::Max(0, First); Index < Body.Layers.Num(); ++Index)
	{
		const FMurimResidentPlayer::FLayer& Layer = Body.Layers[Index];
		if (Index == First)
		{
			SampleBody(Output, *Layer.Sequence, Layer.Sec);
			continue;
		}
		FPoseContext Over(Output);
		Over.ResetToRefPose();
		SampleBody(Over, *Layer.Sequence, Layer.Sec);
		for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
		{
			Output.Pose[Bone].BlendWith(Over.Pose[Bone], Layer.Weight);
		}
		TakeSpares(Output.Pose, Over.Pose);
	}
}

/** The whole body shifts first, then each leg reaches for the place where its sole stands. */
void FMurimResidentAnimProxy::PlaceFeet(FCompactPose& Pose) const
{
	if (!Body.bFeet)
	{
		return;
	}
	FTransform& Root = Pose[FCompactPoseBoneIndex(0)];
	Root.AddToTranslation(Component.InverseTransformVector(Body.ShiftCm));
	// The step model knows the hips from the clips. Between two clips the drawn ones can lie a little elsewhere.
	FVector More = FVector::ZeroVector;
	for (int32 Pass = 0; Pass < 8; ++Pass)
	{
		const FVector Before = More;
		More += Rig.Lacks(Pose, 0, Body.Feet[0], Component, More);
		More += Rig.Lacks(Pose, 1, Body.Feet[1], Component, More);
		if (More.Equals(Before, 0.001))
		{
			break;
		}
	}
	Root.AddToTranslation(More);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const bool bBed = !BedHandCm.IsZero();
		if (bBed && (Body.Tuck[Side] > 0.0 || Body.LowerHeelCm[Side] > 0.0))
		{
			Rig.TuckLeg(Pose, Side, Body.Tuck[Side], Body.LowerHeelCm[Side]);
		}
		Rig.SolveLeg(Pose, Side, Body.Feet[Side], Component, bBed);
	}
	Rig.SolveArm(Pose, Reach);
}

/** Leave knees and sandals in place. Carry the separate IK chain for tools and dishes with the chest. */
void FMurimResidentAnimProxy::TurnWithTools(FCompactPose& Pose) const
{
	const double Turn = MealTurnDeg + Body.WorkTurnDeg;
	if (FMath::IsNearlyZero(Turn))
	{
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const auto Find = [&Bones](int32 Index)
	{
		return Index == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE)
		                           : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
	};
	const FCompactPoseBoneIndex Chest = Find(Spine[4]);
	const FCompactPoseBoneIndex Grip = Find(Spares[0]);
	if (!Chest.IsValid() || !Grip.IsValid())
	{
		return;
	}
	const FTransform Before = FMurimResidentRig::ComponentOf(Pose, Chest);
	TurnSpine(Pose, Turn);
	const FTransform Grasp = FMurimResidentRig::ComponentOf(Pose, Grip).GetRelativeTransform(Before);
	const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Grip));
	Pose[Grip] = (Grasp * FMurimResidentRig::ComponentOf(Pose, Chest)).GetRelativeTransform(Parent);
}

void FMurimResidentAnimProxy::TurnSpine(FCompactPose& Pose, double YawDeg) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	constexpr double Shares[] = {0.16, 0.22, 0.24, 0.22, 0.16};
	double Share = 0.0;
	for (int32 Link = 0; Link < UE_ARRAY_COUNT(Spine); ++Link)
	{
		Share += Shares[Link];
		const FCompactPoseBoneIndex Bone = Spine[Link] == INDEX_NONE
		                                       ? FCompactPoseBoneIndex(INDEX_NONE)
		                                       : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spine[Link]));
		if (Bone.IsValid())
		{
			const FQuat Under = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Bone)).GetRotation();
			const FQuat Turn = FRotator(0, YawDeg * Share, 0).Quaternion();
			Pose[Bone].SetRotation((Under.Inverse() * Turn * Under * Pose[Bone].GetRotation()).GetNormalized());
			Share = 0.0;
		}
	}
}

/** Slide a full-length broom through both fists until its lowest twig touches the same boards it
 * rests on at the wall. On a high return stroke stand it more upright to keep the top in reach. */
double FMurimResidentAnimProxy::SweepFloor(FTransform& Stroke, const FTransform& Parked) const
{
	Stroke.AddToTranslation(FVector(0.0, BrushForward, 0.0));
	const double Floor = BrushHeight(Parked, BroomInGrip);
	const auto Shaft = [&]() { return (Stroke.GetRotation() * BroomInGrip).GetAxisZ(); };
	const auto Slide = [&]() { return (Floor - BrushHeight(Stroke, BroomInGrip)) / FMath::Max(0.1, Shaft().Z); };
	const double Shortest = BrushRise[1] - 2.0; // Leave at least 10 of the 12 cm above the upper grip.
	if (Slide() < Shortest)
	{
		const FQuat Start = Stroke.GetRotation();
		const FQuat Upright = FQuat::FindBetweenNormals(Shaft(), FVector::UpVector) * Start;
		double Low = 0.0, High = 1.0;
		for (int32 Pass = 0; Pass < 10; ++Pass)
		{
			const double Tilt = (Low + High) * 0.5;
			Stroke.SetRotation(FQuat::Slerp(Start, Upright, Tilt));
			if (Slide() < Shortest)
			{
				Low = Tilt;
			}
			else
			{
				High = Tilt;
			}
		}
		Stroke.SetRotation(FQuat::Slerp(Start, Upright, High));
	}
	const double Cm = Slide();
	Stroke.AddToTranslation(Shaft() * Cm);
	return Cm;
}

/** Keep the cane in the house and guide it from the wall into the stroke, then back again. */
void FMurimResidentAnimProxy::HandleBroom(FCompactPose& Pose) const
{
	if (Handoff != EMurimResidentMove::Sweep || Spares[1] == INDEX_NONE)
	{
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FCompactPoseBoneIndex Bone = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[1]));
	if (!Bone.IsValid())
	{
		return;
	}
	const double Grip = FMath::SmoothStep(0.0, FMurimResidentPlayer::BroomGripSec, EdgeSec);
	const double Lift = FMath::SmoothStep(FMurimResidentPlayer::BroomGripSec, 1.1, EdgeSec);
	const FTransform InHand = FMurimResidentRig::ComponentOf(Pose, Bone);
	const FTransform Parked = Stored[1].GetRelativeTransform(Component);
	FTransform InUse = InHand;
	const double Slide = SweepFloor(InUse, Parked);
	FTransform At;
	At.Blend(Parked, InUse, Lift);
	// Swing the twigs clear of the ankles on the way to and from the wall.
	const double Arc = 4.0 * Lift * (1.0 - Lift);
	At.AddToTranslation(FVector(0, 3.0 * Arc, 9.0 * Arc));
	At.SetRotation(FQuat(FVector::XAxisVector, FMath::DegreesToRadians(11.0 * Arc)) * At.GetRotation());
	const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Bone));
	Pose[Bone] = At.GetRelativeTransform(Parent);

	// The other hand slides onto the lower shaft once it is close enough.
	const FVector Along = (At.GetRotation() * BroomInGrip).GetAxisZ();
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		FTransform Hold = At;
		Hold.AddToTranslation(Along * (Lift * (BrushRise[Hand] - Slide)));
		if (Hand == 1)
		{
			// Take the near side of the parked shaft below its usual grip.
			const FQuat Near(Along, FMath::DegreesToRadians(-150.0 * (1.0 - Lift)));
			Hold.SetRotation(Near * Hold.GetRotation());
			Hold.AddToTranslation(Along * (-14.0 * (1.0 - Lift)));
		}
		const double Share = Hand == 1 ? Grip : FMath::SmoothStep(0.58, 0.95, Lift);
		FMurimResidentRig::FGripHint Hint{FVector::ZeroVector, 0.0};
		if (Hand == 0 && Body.Fit == EMurimResidentFit::Silk)
		{
			// Lift the lower elbow clear of the shaft as the fingers close around it.
			const double Out = FMath::Clamp((Share - 0.15) / 0.85, 0.0, 1.0);
			Hint.Direction = FVector(1.0, 0.0, -0.1 - 1.5 * Along.Y);
			Hint.Weight = Out * Out;
		}
		Rig.FollowGrip(Pose, Hand, InHand.Inverse() * Hold, Share, Hint);
	}
}

/** Lean into reach while the bowl and chopsticks still rest on the boards. Take the bowl by its rim
 * and cradle it from beneath only after lifting. Reverse the reach to return everything to its place. */
void FMurimResidentAnimProxy::ServeMeal(FCompactPose& Pose) const
{
	if (Body.AtStool > 0 && !Serving.RestLeft.IsZero())
	{
		Rig.FollowGrip(Pose, 0, FTransform(Serving.RestLeft), Body.AtStool);
	}
	constexpr double RaisedSec = 1.28;
	if (Handoff != EMurimResidentMove::Eat || Spine[0] == INDEX_NONE)
	{
		return;
	}
	if (EdgeSec >= RaisedSec)
	{
		Rig.FollowGrip(Pose, 0, FTransform(-Serving.UnderBowlCm * FVector::UpVector), 1.0);
		SkimRice(Pose);
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FCompactPoseBoneIndex Waist = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spine[0]));
	if (!Waist.IsValid())
	{
		return;
	}
	const double Grip = FMath::SmoothStep(0.0, FMurimResidentPlayer::MealGripSec, EdgeSec);
	const double Lift = FMath::SmoothStep(FMurimResidentPlayer::MealGripSec, RaisedSec, EdgeSec);
	const double Lean = Grip * (1.0 - Lift);
	const FTransform Pelvis = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Waist));
	const FVector Hip = Pelvis.GetLocation();
	const FVector Meal = Component.InverseTransformPosition(0.5 * (Stored[0].GetLocation() + Stored[1].GetLocation()));
	const FVector Ahead = (Meal - Hip).GetSafeNormal2D();
	const FVector Up = FVector::UpVector;
	const FVector Right = Up ^ Ahead;
	const FQuat Turn = FQuat(Right, FMath::DegreesToRadians(Serving.LeanDeg * Lean)) *
	                   FQuat(Up, FMath::DegreesToRadians(Serving.TurnDeg * Lean));
	const FTransform Bend(Turn, Hip - Turn.RotateVector(Hip));
	Pose[Waist] = (FMurimResidentRig::ComponentOf(Pose, Waist) * Bend).GetRelativeTransform(Pelvis);
	if (Serving.ChinDeg != 0.0 && Chain[0] != INDEX_NONE)
	{
		const FCompactPoseBoneIndex Neck = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Chain[0]));
		if (Neck.IsValid())
		{
			const FQuat Under = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Neck)).GetRotation();
			const FQuat Chin(Right, FMath::DegreesToRadians(Serving.ChinDeg * Lean));
			Pose[Neck].SetRotation((Under.Inverse() * Chin * Under * Pose[Neck].GetRotation()).GetNormalized());
		}
	}
	TakeDishes(Pose, Bend, Ahead, Grip, Lift);
	if (Lift > 0.0)
	{
		SkimRice(Pose);
	}
}

/** The two tips sit 15.5 cm along the shafts from the pinch. Let them dip into the rice
 * near the middle but lift the wrist as they cross the lip, even when setting down. */
void FMurimResidentAnimProxy::SkimRice(FCompactPose& Pose) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	if (Spares[2] == INDEX_NONE || Spares[3] == INDEX_NONE)
	{
		return;
	}
	const FCompactPoseBoneIndex Left = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[2]));
	const FCompactPoseBoneIndex Right = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[3]));
	if (!Left.IsValid() || !Right.IsValid())
	{
		return;
	}
	const FTransform Bowl = FTransform(ToJoint[0].Inverse()) * FMurimResidentRig::ComponentOf(Pose, Left);
	const FTransform Sticks = FMurimResidentRig::ComponentOf(Pose, Right);
	const FVector End = Sticks.TransformPosition(ToJoint[1].UnrotateVector(FVector(0, 15.5, 0)));
	const FVector Tip = Bowl.InverseTransformPosition(End);
	const double Radius = Tip.Size2D();
	const double Near = (1.0 - FMath::SmoothStep(-3.0, 9.0, Tip.Z)) * (1.0 - FMath::SmoothStep(7.5, 13.0, Radius));
	if (Near > 0.0)
	{
		const double Rim = FMath::SmoothStep(1.8, 5.0, Radius);
		const FVector Rise = Bowl.TransformVector(FVector(0, 0, Near * (3.25 + 1.95 * Rim)));
		const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Right));
		Pose[Right].AddToTranslation(Parent.InverseTransformVector(Rise));
		Rig.FollowGrip(Pose, 1, FTransform(Rise), 1.0);
	}
}

void FMurimResidentAnimProxy::TakeDishes(FCompactPose& Pose, const FTransform& Bend, const FVector& Ahead, double Grip,
                                         double Lift) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FVector Up = FVector::UpVector;
	const FVector Right = Up ^ Ahead;
	const double Lean = Grip * (1.0 - Lift);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (Spares[2 + Side] == INDEX_NONE)
		{
			continue;
		}
		const FCompactPoseBoneIndex Bone = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[2 + Side]));
		if (!Bone.IsValid())
		{
			continue;
		}
		const FTransform InHand = FMurimResidentRig::ComponentOf(Pose, Bone);
		const bool bBowl = Side == 0;
		const double Arc = 4.0 * Lift * (1.0 - Lift);
		FTransform At;
		At.Blend(Stored[Side].GetRelativeTransform(Component), InHand, Lift);
		// Bring the tips over the rim before turning them towards the rice.
		const FVector& Path = Serving.OverTable;
		const FVector DrawBack = Path.X * Ahead + Path.Y * Right + Path.Z * Up;
		const FVector Over = bBowl ? FVector::ZeroVector : 9.0 * Up + 6.0 * Right;
		At.AddToTranslation((DrawBack + Over) * Arc);
		const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Bone));
		Pose[Bone] = At.GetRelativeTransform(Parent);

		const double Tilt = FMath::DegreesToRadians(33.0);
		const FQuat Wrist(Up, FMath::DegreesToRadians(Serving.WristDeg));
		const FVector Pinch = FMath::Sin(Tilt) * Right + FMath::Cos(Tilt) * Up;
		const FQuat Orientation = bBowl ? FRotationMatrix::MakeFromXY(-Right, -Up).ToQuat()
		                                : Wrist * FRotationMatrix::MakeFromXY(Pinch, Ahead).ToQuat();
		const FVector Offset = bBowl ? Serving.Bowl : Serving.Sticks;
		const FVector Rim = Offset.X * Ahead + Offset.Y * Right + Offset.Z * Up;
		const FVector Roll = bBowl ? FVector::ZeroVector : Right;
		const FQuat Rotate = FMurimResidentRig::TurnGrip(Orientation * ToJoint[Side], InHand.GetRotation(), Lift, Roll);
		const double Drop = bBowl ? Serving.UnderBowlCm * FMath::SmoothStep(0.01, 0.25, Lift) * (1.0 + 0.55 * Arc)
		                          : 0.45 * (1.0 - Lift) + 0.83 * Arc;
		const FVector AtGrip = At.GetLocation() + Rim * (1.0 - Lift) + Up * (4.0 * Serving.Arc * (1.0 - Grip) - Drop);
		const FTransform Motion = (InHand * Bend).Inverse() * FTransform(Rotate, AtGrip);
		const FVector Outside = -0.25 * Ahead + (bBowl ? -Right : Right) + 0.8 * Up;
		// Keep the loose sleeves outside the knees until the hands have come up.
		Rig.FollowGrip(Pose, Side, Motion, Grip, {Outside, 0.9 * FMath::Pow(Lean, 0.65), Roll});
	}
}

/** The projecting loops need clearance to the left of the calf, also while standing on the ground. */
void FMurimResidentAnimProxy::LiftCrate(FCompactPose& Pose) const
{
	const double Phase = Body.PackPhase;
	// The component switch at .76 uses the preceding evaluated pose on take-off.
	if (Phase < 0.0 || Phase > 0.80 || Spares[1] == INDEX_NONE)
	{
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FCompactPoseBoneIndex Pack = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[1]));
	if (!Pack.IsValid())
	{
		return;
	}
	const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Pack));
	FTransform Raised = FMurimResidentRig::ComponentOf(Pose, Pack);
	const double Frame = Phase * 80.0;
	const double Left = 8.0 * (1.0 - FMath::SmoothStep(45.0, 55.0, Frame));
	Raised.AddToTranslation(FVector(Left, 0.0, 0.0));
	if (Frame > 47.0)
	{
		// In the bind pose, tip the crate around the upper back as the loose loops come over
		// the shoulder. Guide them forward around the jacket before settling against the chest.
		const FVector Pivot(0.0, -17.0, 123.0);
		const double Over = FMath::SmoothStep(47.0, 51.0, Frame);
		// The rigid prop settles toward the shape of the rope on the moving shoulder.
		const double Settle = FMath::SmoothStep(54.0, 59.0, Frame);
		const FQuat OverShoulder(FVector::XAxisVector, FMath::DegreesToRadians(2.0 * Over));
		const FQuat Seated(FVector(2.0, -2.0, -1.0) / 3.0, FMath::DegreesToRadians(1.5));
		const FQuat Tilt = FQuat::Slerp(OverShoulder, Seated, Settle);
		const double Ahead = Over * (0.1 * (1.0 - Settle) + 2.5 * (1.0 - FMath::SmoothStep(51.0, 58.0, Frame)));
		const FTransform Loose(Tilt, Pivot - Tilt.RotateVector(Pivot) + FVector(0, Ahead, 0));
		Raised = CrateInGrip.Inverse() * Loose * CrateInGrip * Raised;
	}
	// Lift from above the wooden box. Swing it clear of the knee before rolling the weight
	// over the shoulder. Pivot in crate space so the same arc works while setting it down.
	const double Swing = FMath::SmoothStep(34.0, 44.0, Frame) - FMath::SmoothStep(44.0, 53.0, Frame);
	const double Arc = FMath::SmoothStep(35.0, 46.0, Frame) - FMath::SmoothStep(46.0, 56.0, Frame);
	const FVector Centre(0.5, -7.4, 129.1);
	const FQuat Tip(FVector::XAxisVector, FMath::DegreesToRadians(32.0 * Swing));
	const FTransform Heave(Tip, Centre - Tip.RotateVector(Centre));
	Raised = CrateInGrip.Inverse() * Heave * CrateInGrip * Raised;
	Raised.AddToTranslation(FVector(5.0, -10.0, -3.0) * Arc);
	Pose[Pack] = Raised.GetRelativeTransform(Parent);
	const double Bend = FMath::SmoothStep(5.0, 20.0, Frame) * (1.0 - FMath::SmoothStep(36.0, 51.0, Frame));
	TurnSpine(Pose, -10.0 * Bend);
	Rig.TakeRope(Pose, CrateInGrip * Raised, Frame);
}

/** The held mesh and the vertices in the body have the same bind positions. Ease each
 * carrier onto the joint that will be drawing the piece, in either direction. */
void FMurimResidentAnimProxy::MatchGear(FCompactPose& Pose) const
{
	if (Body.HandOver <= 0.0)
	{
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Worn); ++Index)
	{
		if (Worn[Index] == INDEX_NONE || Spares[2 + Index] == INDEX_NONE)
		{
			continue;
		}
		const FCompactPoseBoneIndex Joint = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Worn[Index]));
		const FCompactPoseBoneIndex Grip = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Spares[2 + Index]));
		if (Joint.IsValid() && Grip.IsValid())
		{
			const FTransform At = InGrip[Index] * FMurimResidentRig::ComponentOf(Pose, Joint);
			const FTransform Parent = FMurimResidentRig::ComponentOf(Pose, Bones.GetParentBoneIndex(Grip));
			Pose[Grip].BlendWith(At.GetRelativeTransform(Parent), Body.HandOver);
		}
	}
}

bool FMurimResidentAnimProxy::Evaluate(FPoseContext& Output)
{
	Output.ResetToRefPose();
	PoseBody(Output);
	PlaceFeet(Output.Pose);
	// Sitting at the table shares the same keys, but the sleeve has no bed rail to clear.
	if ((Body.GatherCuff > 0.0 || !Body.DrapeCm.IsZero()) && !BedHandCm.IsZero() &&
	    FVector::DistSquared(Component.GetLocation(), BedHandCm) < FMath::Square(150.0))
	{
		Rig.GatherSilk(Output.Pose, Component.InverseTransformVector(FVector::UpVector), Body.GatherCuff, Body.DrapeCm);
	}
	if ((Body.OnQuilt > 0.0 || Body.PalmLiftCm != 0.0) && !BedHandCm.IsZero())
	{
		const FVector Lift = Component.InverseTransformVector(FVector::UpVector * Body.PalmLiftCm);
		Rig.BraceOnBed(Output.Pose, Component.InverseTransformPosition(BedHandCm), Body.OnQuilt, Lift);
	}
	TurnWithTools(Output.Pose);
	if (Body.ThreadTiltDeg != 0.0 || Body.ThreadDropCm != 0.0)
	{
		Rig.InspectThread(Output.Pose, Body.ThreadTiltDeg, Body.ThreadDropCm);
	}
	if (Body.OnBolster > 0.0)
	{
		Rig.SettlePorter(Output.Pose, Body.OnBolster);
	}
	HandleBroom(Output.Pose);
	ServeMeal(Output.Pose);
	LiftCrate(Output.Pose);
	MatchGear(Output.Pose);
	const int32 HeadJoint = Chain[ChainLength - 1];
	const FCompactPoseBoneIndex Head =
	    HeadJoint == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE)
	                            : Output.Pose.GetBoneContainer().MakeCompactPoseIndex(FMeshPoseBoneIndex(HeadJoint));
	if (Head.IsValid())
	{
		ReadStance(FMurimResidentRig::ComponentOf(Output.Pose, Head));
		TurnHead(Output.Pose);
		AimEyes(FMurimResidentRig::ComponentOf(Output.Pose, Head));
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
		const float Shown =
		    Slots.IsValidIndex(MurimResidentMaterial::GarmentSlot) ? Slots[MurimResidentMaterial::GarmentSlot] : 0.0f;
		if (Shown != static_cast<float>(Level))
		{
			Mesh->SetCustomPrimitiveDataFloat(MurimResidentMaterial::GarmentSlot, static_cast<float>(Level));
		}
	}
}
