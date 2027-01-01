#include "Residents/MurimResidentRig.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "BoneContainer.h"
#include "Engine/SkeletalMesh.h"
#include "MurimResidentSoles.h"
#include "MurimResidentTypes.h"

namespace
{
const TCHAR* const LegNames[2][FMurimResidentRig::JointCount] = {
    {TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), TEXT("ball_l")},
    {TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), TEXT("ball_r")}};
const TCHAR* const ArmNames[2][3] = {{TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l")},
                                     {TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r")}};
const TCHAR* const KnuckleNames[2][2] = {{TEXT("middle_01_l"), TEXT("middle_03_l")},
                                         {TEXT("middle_01_r"), TEXT("middle_03_r")}};

constexpr double LeastKneeCm = 1.0;
constexpr double KneeAheadCm = 6.0; // As in pose_clips.py plant
constexpr double MostReach = 0.9995;
constexpr double StraightLeg = 0.999;
constexpr double MostTilt = 0.45;
constexpr double PalmShare = 0.75; // From the wrist to the knuckles

/** The mesh faces +Y. */
FVector ToBody(const FVector& Component)
{
	return FVector(Component.Y, -Component.X, Component.Z);
}

FVector Flat(const FVector& V)
{
	return FVector(V.X, V.Y, 0.0);
}
} // namespace

FTransform FMurimResidentRig::SampleJoint(const UAnimSequence& Clip, int32 Joint, double Seconds)
{
	const FReferenceSkeleton& Joints = Clip.GetSkeleton()->GetReferenceSkeleton();
	const FAnimExtractContext Sample(Seconds);
	FTransform Out = FTransform::Identity;
	for (int32 Bone = Joint; Bone != INDEX_NONE; Bone = Joints.GetParentIndex(Bone))
	{
		FTransform Local = Joints.GetRefBonePose()[Bone];
		Clip.GetBoneTransform(Local, FSkeletonPoseBoneIndex(Bone), Sample, false);
		Out = Out * Local;
	}
	return Out;
}

FTransform FMurimResidentRig::ComponentOf(const FCompactPose& Pose, FCompactPoseBoneIndex Bone)
{
	FTransform Out = Pose[Bone];
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (FCompactPoseBoneIndex Up = Bones.GetParentBoneIndex(Bone); Up.IsValid(); Up = Bones.GetParentBoneIndex(Up))
	{
		Out = Out * Pose[Up];
	}
	return Out;
}

/** The sole as it was measured on the shoes themselves, seen from the ankle. */
void FMurimResidentRig::ReadOutline(int32 Id, int32 Side, const FVector& Ankle, FMurimResidentShoe& Shoe)
{
	const MurimResidentSoles::FPair& Pair = MurimResidentSoles::ById[Id];
	const MurimResidentSoles::FShoe& Known = Side == 0 ? Pair.Left : Pair.Right;
	const FVector Ahead = FRotator(0.0, Shoe.AheadDeg, 0.0).Vector();
	const FVector Right(-Ahead.Y, Ahead.X, 0.0);
	const FVector Heel = FVector(Known.HeelX, Known.HeelY, 0.0) - Ankle;
	const FVector Toe = FVector(Known.ToeX, Known.ToeY, 0.0) - Ankle;
	const double Long = FMath::Max(1.0, (Toe - Heel) | Ahead);
	Shoe.RadiusCm = Known.Radius;
	Shoe.HeelBackCm = Shoe.BackCm = Known.Radius - (Heel | Ahead);
	Shoe.ToeAheadCm = (Toe | Ahead) + Known.Radius;
	Shoe.HeelAsideCm = Heel | Right;
	Shoe.BallAsideCm = FMath::Lerp(Heel | Right, Toe | Right, (Shoe.BallAheadCm - (Heel | Ahead)) / Long);
	Shoe.Outward = Side == 0 ? -1.0 : 1.0;
}

bool FMurimResidentRig::Read(const USkeletalMesh& Mesh, const UAnimSequence& Stance, int32 Id)
{
	bReady = false;
	const FReferenceSkeleton& Joints = Mesh.GetRefSkeleton();
	const USkeleton* Skeleton = Stance.GetSkeleton();
	if (!Skeleton || Skeleton != Mesh.GetSkeleton())
	{
		return false;
	}
	const FReferenceSkeleton& Known = Skeleton->GetReferenceSkeleton();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FLeg& Leg = Legs[Side];
		FTransform Now[JointCount];
		for (int32 Joint = 0; Joint < JointCount; ++Joint)
		{
			Leg.Joints[Joint] = Joints.FindBoneIndex(LegNames[Side][Joint]);
			const int32 InClip = Known.FindBoneIndex(LegNames[Side][Joint]);
			if (Leg.Joints[Joint] == INDEX_NONE || InClip == INDEX_NONE)
			{
				return false;
			}
			Now[Joint] = SampleJoint(Stance, InClip, 0.0);
		}
		Leg.Foot = Now[Foot];
		Leg.Ball = Now[Ball];
		const FVector Toe = Now[Ball].GetLocation() - Now[Foot].GetLocation();
		Leg.Ahead = Flat(Toe).GetSafeNormal();
		FMurimResidentShoe& Shoe = Leg.Shoe;
		const FVector Ahead = ToBody(Leg.Ahead);
		Shoe.AheadDeg = FMath::RadiansToDegrees(FMath::Atan2(Ahead.Y, Ahead.X));
		Shoe.AnkleUpCm = Now[Foot].GetLocation().Z;
		Shoe.BallUpCm = Now[Ball].GetLocation().Z;
		Shoe.BallAheadCm = Flat(Toe).Size();
		Shoe.LegCm = FVector::Dist(Now[Thigh].GetLocation(), Now[Calf].GetLocation()) +
		             FVector::Dist(Now[Calf].GetLocation(), Now[Foot].GetLocation());
		if (Id >= 1 && Id <= FMurimResidentsConfig::CastSize)
		{
			ReadOutline(Id, Side, Flat(ToBody(Now[Foot].GetLocation())), Shoe);
		}
		for (int32 Joint = 0; Joint < 3; ++Joint)
		{
			Arms[Side][Joint] = Joints.FindBoneIndex(ArmNames[Side][Joint]);
		}
		Knuckles[Side][0] = Joints.FindBoneIndex(KnuckleNames[Side][0]);
		Knuckles[Side][1] = Joints.FindBoneIndex(KnuckleNames[Side][1]);
	}
	bReady = true;
	return true;
}

void FMurimResidentRig::FitHeel(int32 Side, const FTransform& Foot)
{
	FLeg& Leg = Legs[Side];
	FQuat Tilt, Twist;
	(Foot.GetRotation() * Leg.Foot.GetRotation().Inverse()).ToSwingTwist(FVector::ZAxisVector, Tilt, Twist);
	const double ToesUp = Tilt.RotateVector(Twist.RotateVector(Leg.Ahead)).Z;
	if (ToesUp > 0.08)
	{
		// The ankle turned about a point on the ground, so its height gives the distance to that point.
		const double Level = FMath::Sqrt(1.0 - ToesUp * ToesUp);
		const double Back = (Foot.GetLocation().Z - Leg.Shoe.AnkleUpCm * Level) / ToesUp;
		if (Back > 2.0 && Back < 14.0)
		{
			Leg.Shoe.HeelBackCm = Back;
		}
	}
}

FMurimResidentSole FMurimResidentRig::ReadSole(int32 Side, const FTransform& Foot, const FTransform& Ball) const
{
	const FLeg& Leg = Legs[Side];
	FQuat Tilt, Twist;
	(Foot.GetRotation() * Leg.Foot.GetRotation().Inverse()).ToSwingTwist(FVector::ZAxisVector, Tilt, Twist);
	const FVector Ahead = Twist.RotateVector(Leg.Ahead);
	FMurimResidentSole Out;
	Out.PitchDeg = -FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Tilt.RotateVector(Ahead).Z, -1.0, 1.0)));
	Out.Print.YawDeg = Twist.Rotator().Yaw;
	FVector Place;
	if (Out.PitchDeg > 0.0)
	{
		const FVector ToBall = Twist.RotateVector(Leg.Ball.GetLocation() - Leg.Foot.GetLocation());
		Place = Ball.GetLocation() - Flat(ToBall);
		Out.LiftCm = Ball.GetLocation().Z - Leg.Shoe.BallUpCm;
	}
	else
	{
		const FVector ToHeel = -Leg.Shoe.HeelBackCm * Ahead - FVector(0.0, 0.0, Leg.Shoe.AnkleUpCm);
		const FVector Heel = Foot.GetLocation() + Tilt.RotateVector(ToHeel);
		Place = Heel - Flat(ToHeel);
		Out.LiftCm = Heel.Z;
	}
	Out.Print.PlaceCm = Flat(ToBody(Place));
	return Out;
}

FVector FMurimResidentRig::HipOf(int32 Side, const FTransform& Hip) const
{
	return ToBody(Hip.GetLocation());
}

void FMurimResidentRig::Place(int32 Side, const FMurimResidentFootPose& Pose, const FTransform& Component,
                              FTransform& Foot, FTransform& Ball) const
{
	const FLeg& Leg = Legs[Side];
	const FVector Up = FVector::ZAxisVector;
	const FVector Ground = Component.InverseTransformPosition(Pose.Print.PlaceCm);
	// The component is turned by -90 degrees against the body.
	const FQuat Turn(FRotator(0.0, Pose.Print.YawDeg - Component.Rotator().Yaw - 90.0, 0.0));
	const FVector Ahead = Turn.RotateVector(Leg.Ahead);
	const FVector Side3D = Up ^ Ahead;
	const auto Lean = [&Side3D](double Deg) { return FQuat(Side3D, FMath::DegreesToRadians(Deg)); };
	const FMurimResidentShoe& Shoe = Leg.Shoe;
	const bool bOnBall = Pose.PitchDeg > 0.0;
	const FVector Pivot =
	    Ground + Ahead * (bOnBall ? Shoe.BallAheadCm : -Shoe.HeelBackCm) + Up * (bOnBall ? Shoe.BallUpCm : 0.0);
	const FQuat Tilt = Lean(Pose.PitchDeg);
	const FQuat Slope = Lean(-Pose.SlopeDeg);
	const FVector Ankle = Pivot + Tilt.RotateVector(Ground + Up * Shoe.AnkleUpCm - Pivot);
	Foot.SetLocation(Ground + Slope.RotateVector(Ankle - Ground) + Component.InverseTransformVector(Up * Pose.LiftCm));
	Foot.SetRotation((Slope * Tilt * Turn * Leg.Foot.GetRotation()).GetNormalized());
	// Flat toes stay on the ground below a raised heel.
	const FQuat Toes = bOnBall ? Lean(Pose.PitchDeg * Pose.ToesFree01) : Tilt;
	Ball.SetRotation((Slope * Toes * Turn * Leg.Ball.GetRotation()).GetNormalized());
}

bool FMurimResidentRig::Find(const FCompactPose& Pose, TConstArrayView<int32> Joints, FCompactPoseBoneIndex* Out)
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (int32 Index = 0; Index < Joints.Num(); ++Index)
	{
		Out[Index] = Joints[Index] == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE)
		                                         : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Joints[Index]));
		if (!Out[Index].IsValid())
		{
			return false;
		}
	}
	return true;
}

/** Brings the end of a two-part limb to its goal. The middle joint keeps its side. */
void FMurimResidentRig::SolveLimb(FCompactPose& Pose, const FCompactPoseBoneIndex (&Bones)[3], const FLimbGoal& Goal)
{
	const FCompactPoseBoneIndex Above = Pose.GetBoneContainer().GetParentBoneIndex(Bones[0]);
	const FTransform Root = Above.IsValid() ? ComponentOf(Pose, Above) : FTransform::Identity;
	const FTransform First = Pose[Bones[0]] * Root;
	const FTransform Second = Pose[Bones[1]] * First;
	const FTransform Third = Pose[Bones[2]] * Second;
	const FVector A = First.GetLocation();
	const double Upper = FVector::Dist(A, Second.GetLocation());
	const double Lower = FVector::Dist(Second.GetLocation(), Third.GetLocation());
	const FVector Way = Goal.EndCm - A;
	const FVector Axis = Way.GetSafeNormal();
	const double Reach = FMath::Clamp(Way.Size(), FMath::Abs(Upper - Lower) + 0.01, (Upper + Lower) * MostReach);
	FVector Aside = Goal.Hint - Axis * (Axis | Goal.Hint);
	if (const double Ahead = Aside | Goal.AheadCm; !Goal.AheadCm.IsZero() && Ahead < LeastKneeCm)
	{
		const FVector Bends = Goal.AheadCm - Axis * (Axis | Goal.AheadCm);
		Aside += Bends * ((LeastKneeCm - Ahead) / FMath::Max(0.05, Bends | Goal.AheadCm));
	}
	Aside = Aside.GetSafeNormal();
	const double Cos = FMath::Clamp((Upper * Upper + Reach * Reach - Lower * Lower) / (2.0 * Upper * Reach), -1.0, 1.0);
	const FVector Middle = A + Axis * (Upper * Cos) + Aside * (Upper * FMath::Sqrt(1.0 - Cos * Cos));
	const FVector End = A + Axis * Reach;
	const FQuat FirstTurn = FQuat::FindBetweenVectors(Second.GetLocation() - A, Middle - A) * First.GetRotation();
	const FQuat SecondTurn =
	    FQuat::FindBetweenVectors(Third.GetLocation() - Second.GetLocation(), End - Middle) * Second.GetRotation();
	Pose[Bones[0]].SetRotation((Root.GetRotation().Inverse() * FirstTurn).GetNormalized());
	Pose[Bones[1]].SetRotation((FirstTurn.Inverse() * SecondTurn).GetNormalized());
	Pose[Bones[2]].SetRotation((SecondTurn.Inverse() * Goal.EndTurn).GetNormalized());
}

void FMurimResidentRig::SolveLeg(FCompactPose& Pose, int32 Side, const FMurimResidentFootPose& Goal,
                                 const FTransform& Component) const
{
	FCompactPoseBoneIndex Bones[JointCount] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0),
	                                           FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Goal.Weight <= 0.0 || !Find(Pose, Legs[Side].Joints, Bones))
	{
		return;
	}
	const FVector Hip = ComponentOf(Pose, Bones[Thigh]).GetLocation();
	const FVector Knee = ComponentOf(Pose, Bones[Calf]).GetLocation();
	const FTransform WasFoot = ComponentOf(Pose, Bones[Foot]);
	const FTransform WasBall = ComponentOf(Pose, Bones[Ball]);
	FTransform NewFoot, NewBall;
	Place(Side, Goal, Component, NewFoot, NewBall);
	FLimbGoal Limb;
	Limb.EndCm = FMath::Lerp(WasFoot.GetLocation(), NewFoot.GetLocation(), Goal.Weight);
	Limb.EndTurn = FQuat::Slerp(WasFoot.GetRotation(), NewFoot.GetRotation(), Goal.Weight);
	const FVector Pointed = (Limb.EndTurn * Legs[Side].Foot.GetRotation().Inverse()).RotateVector(Legs[Side].Ahead);
	const FVector Shoe = Flat(Pointed).GetSafeNormal();
	// The knee keeps the plane that the clip gave it and always bends ahead.
	const FQuat Swing = FQuat::FindBetweenVectors(WasFoot.GetLocation() - Hip, Limb.EndCm - Hip);
	Limb.Hint = Swing.RotateVector(Knee - 0.5 * (Hip + WasFoot.GetLocation())) + Shoe * KneeAheadCm;
	Limb.AheadCm = Goal.Weight >= 1.0 ? Shoe : FVector::ZeroVector; // In bed a leg may lie as it likes
	const FCompactPoseBoneIndex Leg[3] = {Bones[Thigh], Bones[Calf], Bones[Foot]};
	SolveLimb(Pose, Leg, Limb);
	const FQuat Toes = FQuat::Slerp(WasBall.GetRotation(), NewBall.GetRotation(), Goal.Weight);
	Pose[Bones[Ball]].SetRotation((Limb.EndTurn.Inverse() * Toes).GetNormalized());
}

FVector FMurimResidentRig::Lacks(const FCompactPose& Pose, int32 Side, const FMurimResidentFootPose& Goal,
                                 const FTransform& Component, const FVector& ShiftCm) const
{
	FCompactPoseBoneIndex Hip[1] = {FCompactPoseBoneIndex(0)};
	if (!Goal.bPlanted || Goal.Weight < 1.0 || !Find(Pose, {Legs[Side].Joints[Thigh]}, Hip))
	{
		return FVector::ZeroVector;
	}
	FTransform NewFoot, NewBall;
	Place(Side, Goal, Component, NewFoot, NewBall);
	const FVector Way = NewFoot.GetLocation() - ComponentOf(Pose, Hip[0]).GetLocation() - ShiftCm;
	const double Over = Way.Size() - Legs[Side].Shoe.LegCm * StraightLeg;
	return Over > 0.0 ? Way.GetSafeNormal() * Over : FVector::ZeroVector;
}

void FMurimResidentRig::FollowGrip(FCompactPose& Pose, int32 Side, const FTransform& Motion, double Share,
                                   FElbowHint Hint) const
{
	FCompactPoseBoneIndex Bones[3] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Share <= 0.0 || !Find(Pose, Arms[Side], Bones))
	{
		return;
	}
	const FVector Shoulder = ComponentOf(Pose, Bones[0]).GetLocation();
	const FVector Elbow = ComponentOf(Pose, Bones[1]).GetLocation();
	const FTransform Hand = ComponentOf(Pose, Bones[2]);
	const FTransform Target = Hand * Motion;
	FLimbGoal Limb;
	Limb.EndCm = FMath::Lerp(Hand.GetLocation(), Target.GetLocation(), Share);
	Limb.EndTurn = FQuat::Slerp(Hand.GetRotation(), Target.GetRotation(), Share);
	Limb.Hint = Elbow - 0.5 * (Shoulder + Hand.GetLocation());
	if (Hint.Weight > 0.0)
	{
		Limb.Hint = FMath::Lerp(Limb.Hint.GetSafeNormal(), Hint.Direction.GetSafeNormal(), Hint.Weight);
	}
	SolveLimb(Pose, Bones, Limb);
}

void FMurimResidentRig::TakeRope(FCompactPose& Pose, const FVector& Loop, double Frame) const
{
	// Open the elbow as the box comes around the hip. Release the strap before it meets the chest.
	const double Share = FMath::SmoothStep(8.0, 22.0, Frame) * (1.0 - FMath::SmoothStep(46.0, 54.0, Frame));
	const double Out = FMath::SmoothStep(35.0, 43.0, Frame) * (1.0 - FMath::SmoothStep(47.0, 54.0, Frame));
	FCompactPoseBoneIndex Finger[2] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Share <= 0.0 || !Find(Pose, Knuckles[0], Finger))
	{
		return;
	}
	const FVector Hold =
	    FMath::Lerp(ComponentOf(Pose, Finger[0]).GetLocation(), ComponentOf(Pose, Finger[1]).GetLocation(), 0.8);
	FollowGrip(Pose, 0, FTransform(Loop - Hold), Share, {FVector(1.0, 0.3, 0), Out});
}

void FMurimResidentRig::SolveArm(FCompactPose& Pose, const FMurimResidentReach& Reach) const
{
	const int32 Side = Reach.bLeft ? 0 : 1;
	FCompactPoseBoneIndex Bones[3] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	FCompactPoseBoneIndex Knuckle[2] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Reach.Weight <= 0.0 || !Find(Pose, Arms[Side], Bones) || !Find(Pose, Knuckles[Side], Knuckle))
	{
		return;
	}
	const FVector Shoulder = ComponentOf(Pose, Bones[0]).GetLocation();
	const FVector Elbow = ComponentOf(Pose, Bones[1]).GetLocation();
	const FTransform Hand = ComponentOf(Pose, Bones[2]);
	const FVector Wrist = Hand.GetLocation();
	const FVector ToKnuckle = ComponentOf(Pose, Knuckle[0]).GetLocation() - Wrist;
	const FVector ToTip = ComponentOf(Pose, Knuckle[1]).GetLocation() - Wrist;
	// Fingers that point at the leaf are raised until they lie along it. The palm then faces it.
	const FVector Fingers = ToTip.GetSafeNormal();
	const double Into = Fingers | Reach.Normal;
	const FVector Along = (Fingers - Reach.Normal * Into + FVector::ZAxisVector * FMath::Abs(Into)).GetSafeNormal();
	const double Arm = FVector::Dist(Shoulder, Elbow) + FVector::Dist(Elbow, Wrist);
	FQuat Raise = FQuat::Identity;
	FVector End = Wrist;
	double Tilt = 0.0; // Sine of the angle by which the fingertips go ahead
	for (int32 Pass = 0; Pass < 3; ++Pass)
	{
		const FVector Way = Along * FMath::Sqrt(1.0 - Tilt * Tilt) - Reach.Normal * Tilt;
		Raise = FQuat::FindBetweenNormals(Fingers, Way);
		End = Reach.PalmCm - Raise.RotateVector(ToKnuckle) * PalmShare;
		for (const FVector& Joint : {ToKnuckle, ToTip})
		{
			// Neither knuckles nor fingertips go into the leaf
			End += Reach.Normal * FMath::Max(0.0, -((End + Raise.RotateVector(Joint) - Reach.PalmCm) | Reach.Normal));
		}
		// An arm that is a little short touches the leaf with its fingers.
		const double Short = FVector::Dist(Shoulder, End) - Arm * MostReach;
		if (Short <= 0.0)
		{
			break;
		}
		Tilt = FMath::Min(MostTilt, Tilt + 1.2 * Short / ToTip.Size());
	}
	FLimbGoal Limb;
	Limb.EndCm = FMath::Lerp(Wrist, End, Reach.Weight);
	Limb.EndTurn = FQuat::Slerp(FQuat::Identity, Raise, Reach.Weight) * Hand.GetRotation();
	Limb.Hint = Elbow - 0.5 * (Shoulder + Wrist);
	// An arm that goes out to the side past a bundle lets the elbow hang. As the clip has it, it would swing back into the
	// jacket. The mesh faces +Y.
	constexpr double AheadShare = 0.6;
	const double Ahead = (Reach.PalmCm - Shoulder).GetSafeNormal() | FVector::YAxisVector;
	const double Aside = FMath::SmoothStep(0.0, 1.0, 1.0 - Ahead / AheadShare) * FMath::Min(1.0, 2.0 * Reach.Weight);
	Limb.Hint = FMath::Lerp(Limb.Hint.GetSafeNormal(), FVector(0.0, 0.35, -1.0).GetSafeNormal(), Aside);
	SolveLimb(Pose, Bones, Limb);
}
