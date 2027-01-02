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

// A straight limb reaches a singularity. Round the corner where the linear reach meets
// its upper bound so the bend grows steadily as the hand or foot comes back in range.
double JointReach(double Distance, double Limit, double SoftCm)
{
	if (SoftCm <= 0.0 || Distance <= Limit - SoftCm)
	{
		return FMath::Min(Distance, Limit);
	}
	const double Remaining = FMath::Max(0.0, Limit + SoftCm - Distance);
	return Limit - Remaining * Remaining / (4.0 * SoftCm);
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
	const double Reach =
	    FMath::Max(FMath::Abs(Upper - Lower) + 0.01, JointReach(Way.Size(), (Upper + Lower) * MostReach, Goal.SoftCm));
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
                                 const FTransform& Component, bool bBed) const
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
	// As a foot leaves or finds the floor, ease the knee guide in with the ankle.
	// The raised knee otherwise jumps when the last trace of ground influence goes.
	const double Weight = bBed ? FMath::SmoothStep(0.0, 1.0, Goal.Weight) : Goal.Weight;
	Limb.EndCm = FMath::Lerp(WasFoot.GetLocation(), NewFoot.GetLocation(), Weight);
	Limb.EndTurn = FQuat::Slerp(WasFoot.GetRotation(), NewFoot.GetRotation(), Weight);
	const FVector Pointed = (Limb.EndTurn * Legs[Side].Foot.GetRotation().Inverse()).RotateVector(Legs[Side].Ahead);
	const FVector Shoe = Flat(Pointed).GetSafeNormal();
	// The knee keeps the plane that the clip gave it and always bends ahead.
	const FQuat Swing = FQuat::FindBetweenVectors(WasFoot.GetLocation() - Hip, Limb.EndCm - Hip);
	const double Guide = bBed ? KneeAheadCm * Weight : KneeAheadCm;
	Limb.Hint = Swing.RotateVector(Knee - 0.5 * (Hip + WasFoot.GetLocation())) + Shoe * Guide;
	Limb.AheadCm = Goal.Weight >= 1.0 ? Shoe : FVector::ZeroVector; // In bed a leg may lie as it likes
	Limb.SoftCm = Goal.Unloaded01 * 7.5;
	const FCompactPoseBoneIndex Leg[3] = {Bones[Thigh], Bones[Calf], Bones[Foot]};
	SolveLimb(Pose, Leg, Limb);
	const FQuat Toes = FQuat::Slerp(WasBall.GetRotation(), NewBall.GetRotation(), Weight);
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

// The chopstick hand makes almost a half turn. As the torso leans, the shortest arc can change
// direction from one frame to the next. Keep rolling over the same side of the wrist throughout.
FQuat FMurimResidentRig::TurnGrip(const FQuat& From, const FQuat& To, double Share, const FVector& RollAxis)
{
	if (RollAxis.IsZero())
	{
		return FQuat::Slerp(From, To, Share);
	}
	if (Share <= 0.0 || Share >= 1.0)
	{
		return Share <= 0.0 ? From : To;
	}
	const FQuat Turn = To * From.Inverse();
	const bool bReverse = (FVector(Turn.X, Turn.Y, Turn.Z) | RollAxis) < 0.0;
	return FQuat::SlerpFullPath(From, bReverse ? -To : To, Share);
}

void FMurimResidentRig::FollowGrip(FCompactPose& Pose, int32 Side, const FTransform& Motion, double Share,
                                   FGripHint Hint) const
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
	Limb.EndTurn = TurnGrip(Hand.GetRotation(), Target.GetRotation(), Share, Hint.RollAxis);
	// Carry the elbow plane with the reach. Projecting the old bend onto the new arm axis
	// can pass through zero and flip the elbow as the broom goes back against the wall.
	const FQuat Swing = FQuat::FindBetweenVectors(Hand.GetLocation() - Shoulder, Limb.EndCm - Shoulder);
	Limb.Hint = Swing.RotateVector(Elbow - 0.5 * (Shoulder + Hand.GetLocation()));
	if (Hint.Weight > 0.0)
	{
		Limb.Hint = FMath::Lerp(Limb.Hint.GetSafeNormal(), Hint.Direction.GetSafeNormal(), Hint.Weight);
	}
	SolveLimb(Pose, Bones, Limb);
}

/** Use the porter's own hooked fingers from the knot on his chest while lifting by that rope. */
void FMurimResidentRig::FitCrate(const USkeletalMesh& Mesh, const UAnimSequence& PutOn)
{
	CrateGrip.Reset();
	if (!PutOn.GetSkeleton() || Arms[0][2] == INDEX_NONE)
	{
		return;
	}
	const FReferenceSkeleton& Bones = Mesh.GetRefSkeleton();
	Sash[0] = Bones.FindBoneIndex(TEXT("aux_rust_knot_1_01"));
	Sash[1] = Bones.FindBoneIndex(TEXT("aux_rust_knot_1_02"));
	Sash[2] = Bones.FindBoneIndex(TEXT("aux_rust_knot_1_03"));
	const FReferenceSkeleton& Source = PutOn.GetSkeleton()->GetReferenceSkeleton();
	const FAnimExtractContext AtKnot(0.76 * PutOn.GetPlayLength());
	for (int32 Index = 0; Index < Bones.GetNum(); ++Index)
	{
		if (Bones.BoneIsChildOf(Index, Arms[0][2]))
		{
			const int32 Joint = Source.FindBoneIndex(Bones.GetBoneName(Index));
			if (Joint != INDEX_NONE)
			{
				FTransform Local = Source.GetRefBonePose()[Joint];
				PutOn.GetBoneTransform(Local, FSkeletonPoseBoneIndex(Joint), AtKnot, false);
				CrateGrip.Add({Index, Local.GetRotation()});
			}
		}
	}
}

void FMurimResidentRig::FitSilk(const USkeletalMesh& Mesh)
{
	const FReferenceSkeleton& Bones = Mesh.GetRefSkeleton();
	LeftCuff[0] = Bones.FindBoneIndex(TEXT("aux_sleeve_l_a_01"));
	LeftCuff[1] = Bones.FindBoneIndex(TEXT("aux_sleeve_l_b_01"));
	// Outer folds on the silk buyer's delivered rig, grouped by where the right leg lifts the cloth.
	const auto Folds = [&Bones](TArray<int32>& Out, TConstArrayView<int32> Suffixes)
	{
		Out.Reset();
		for (int32 Suffix : Suffixes)
		{
			const int32 Joint = Bones.FindBoneIndex(FName(*FString::Printf(TEXT("cloth_%03d"), Suffix)));
			if (Joint != INDEX_NONE)
			{
				Out.Add(Joint);
			}
		}
	};
	Folds(KneeFolds, {43, 76, 103, 110, 134, 138});
	Folds(ShinFolds, {10, 23, 34, 44, 93, 104, 123, 128});
}

void FMurimResidentRig::GatherSilk(FCompactPose& Pose, const FVector& Up, double Cuff, const FVector2D& DrapeCm) const
{
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	if (Cuff > 0.0)
	{
		FCompactPoseBoneIndex Arm[4] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0),
		                                FCompactPoseBoneIndex(0)};
		if (Find(Pose, {Arms[0][1], Arms[0][2], LeftCuff[0], LeftCuff[1]}, Arm))
		{
			// Both halves hang from the forearm. Swing them about its midpoint, leaving the hand alone.
			const FTransform Elbow = ComponentOf(Pose, Arm[0]);
			const FVector Middle = 0.5 * (Elbow.GetLocation() + ComponentOf(Pose, Arm[1]).GetLocation());
			const FQuat Turn(-FVector::YAxisVector, FMath::DegreesToRadians(40.0 * Cuff));
			const FTransform Lift(Turn, Middle - Turn.RotateVector(Middle) + Up * (11.0 * Cuff));
			for (int32 Index : {2, 3})
			{
				Pose[Arm[Index]] = (Pose[Arm[Index]] * Elbow * Lift).GetRelativeTransform(Elbow);
			}
		}
	}
	const auto Raise = [&](TConstArrayView<int32> Folds, double Cm)
	{
		if (Cm <= 0.0)
		{
			return;
		}
		for (int32 Joint : Folds)
		{
			const FCompactPoseBoneIndex Fold = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Joint));
			if (Fold.IsValid())
			{
				const FTransform Parent = ComponentOf(Pose, Bones.GetParentBoneIndex(Fold));
				Pose[Fold].AddToTranslation(Parent.InverseTransformVector(Up * Cm));
			}
		}
	};
	Raise(KneeFolds, DrapeCm.X);
	Raise(ShinFolds, DrapeCm.Y);
}

/** Fold the leg in its own plane. Keep the orientation of the ankle through the turn. */
void FMurimResidentRig::TuckLeg(FCompactPose& Pose, int32 Side, double Share, double LowerHeelCm) const
{
	FCompactPoseBoneIndex Leg[3] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (!Find(Pose, MakeArrayView(Legs[Side].Joints, 3), Leg))
	{
		return;
	}
	const FVector Hip = ComponentOf(Pose, Leg[Thigh]).GetLocation();
	const FVector Knee = ComponentOf(Pose, Leg[Calf]).GetLocation();
	const FTransform Ankle = ComponentOf(Pose, Leg[Foot]);
	const double Reach = FVector::Dist(Hip, Ankle.GetLocation()) / Legs[Side].Shoe.LegCm;
	// A leg that is already bent needs only to lift clear of the pad.
	const double Draw = (0.045 + 0.095 * FMath::SmoothStep(0.63, 0.94, Reach)) * Share;
	FLimbGoal Goal;
	Goal.EndCm = FMath::Lerp(Ankle.GetLocation(), Hip, Draw) + FVector::UpVector * (4.0 * Share - LowerHeelCm);
	Goal.EndTurn = Ankle.GetRotation();
	Goal.Hint = Knee - Hip;
	SolveLimb(Pose, Leg, Goal);
}

void FMurimResidentRig::BraceOnBed(FCompactPose& Pose, const FVector& At, double Share, const FVector& Lift) const
{
	FCompactPoseBoneIndex Finger(0);
	if (Find(Pose, {Knuckles[1][1]}, &Finger))
	{
		const FVector Reach = At - ComponentOf(Pose, Finger).GetLocation();
		FollowGrip(Pose, 1, FTransform(Reach * Share + Lift), 1.0);
	}
}

/** Lower the porter's fingers onto the jacket, keeping the thumbs clear of the sash. */
void FMurimResidentRig::SettlePorter(FCompactPose& Pose, double Share) const
{
	const FVector TurnDeg[2] = {FVector(-1.75, 22.5, 1.2), FVector(-3.3, 8.7, 6.2)};
	const FVector ShiftCm[2] = {FVector(0.2, 1.26, -0.97), FVector(0.97, 0.97, -0.55)};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FCompactPoseBoneIndex Hand(0);
		if (Find(Pose, {Arms[Side][2]}, &Hand))
		{
			const FVector Wrist = ComponentOf(Pose, Hand).GetLocation();
			const FQuat Turn = FQuat::MakeFromRotationVector(TurnDeg[Side] * FMath::DegreesToRadians(1.0));
			FollowGrip(Pose, Side, FTransform(Turn, Wrist + ShiftCm[Side] - Turn.RotateVector(Wrist)), Share);
		}
	}
	// Only the loose ends use these three joints. Leave the knot on the waist.
	// The tip is mostly weighted to the thigh so the drops accumulate down the chain.
	FCompactPoseBoneIndex Tail[3] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Find(Pose, Sash, Tail))
	{
		constexpr double DropCm[] = {1.15, 4.10, 1.95};
		for (int32 Link = 0; Link < 3; ++Link)
		{
			const auto Above = Pose.GetBoneContainer().GetParentBoneIndex(Tail[Link]);
			const FVector Lower = FVector::DownVector * (DropCm[Link] * Share);
			Pose[Tail[Link]].AddToTranslation(Above.IsValid() ? ComponentOf(Pose, Above).InverseTransformVector(Lower)
			                                                  : Lower);
		}
	}
}

/** Rotate both wrists about one point so the strand stays taut and the sliding grip follows it. */
void FMurimResidentRig::InspectThread(FCompactPose& Pose, double AngleDeg, double DropCm) const
{
	FCompactPoseBoneIndex Hands[2] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Find(Pose, {Arms[0][2], Arms[1][2]}, Hands))
	{
		const FVector Mid =
		    0.5 * (ComponentOf(Pose, Hands[0]).GetLocation() + ComponentOf(Pose, Hands[1]).GetLocation());
		const FQuat Tilt(FVector::YAxisVector, FMath::DegreesToRadians(AngleDeg));
		const FTransform Motion(Tilt, Mid - Tilt.RotateVector(Mid) - FVector::UpVector * DropCm);
		FollowGrip(Pose, 0, Motion, 1.0);
		FollowGrip(Pose, 1, Motion, 1.0);
	}
}

/** The free hand braces the thigh, then comes up to help take the weight. The mesh faces +Y. */
void FMurimResidentRig::Brace(FCompactPose& Pose, double Frame) const
{
	const double Share = FMath::SmoothStep(5.0, 21.0, Frame) * (1.0 - FMath::SmoothStep(36.0, 49.0, Frame));
	FCompactPoseBoneIndex Joints[3] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	if (Share <= 0 || !Find(Pose, {Legs[1].Joints[Calf], Arms[1][2], Knuckles[1][1]}, Joints))
	{
		return;
	}
	const FVector Knee = ComponentOf(Pose, Joints[0]).GetLocation();
	const FVector Wrist = ComponentOf(Pose, Joints[1]).GetLocation();
	const FVector Finger = ComponentOf(Pose, Joints[2]).GetLocation();
	const FVector Goal = Knee + FVector(-2.0, 10.0, 22.0);
	const FQuat Turn = FQuat::FindBetweenVectors(Finger - Wrist, FVector(0.25, -0.22, -1.0));
	FollowGrip(Pose, 1, FTransform(Turn, Goal - Turn.RotateVector(Wrist)), Share, {FVector(-1, 0.25, 0), Share});
}

void FMurimResidentRig::TakeRope(FCompactPose& Pose, const FTransform& Crate, double Frame) const
{
	Brace(Pose, Frame);
	const double Share = FMath::SmoothStep(8.0, 22.0, Frame) * (1.0 - FMath::SmoothStep(50.0, 59.0, Frame));
	FCompactPoseBoneIndex Finger[2] = {FCompactPoseBoneIndex(0), FCompactPoseBoneIndex(0)};
	FCompactPoseBoneIndex Hand[1] = {FCompactPoseBoneIndex(0)};
	if (Share <= 0.0 || !Find(Pose, Knuckles[0], Finger) || !Find(Pose, {Arms[0][2]}, Hand))
	{
		return;
	}
	for (const FFinger& Curl : CrateGrip)
	{
		const auto Bone = Pose.GetBoneContainer().MakeCompactPoseIndex(FMeshPoseBoneIndex(Curl.Joint));
		if (Bone.IsValid())
		{
			Pose[Bone].SetRotation(FQuat::Slerp(Pose[Bone].GetRotation(), Curl.Hook, Share));
		}
	}
	// The loop and the knot are points on the same rope in the pack's bind pose.
	const double Slide = FMath::SmoothStep(45.0, 50.0, Frame);
	const FVector Pad(0.0, 3.0 * (1.0 - FMath::SmoothStep(51.0, 54.0, Frame)), 0.0);
	const FVector Loop =
	    Crate.TransformPosition(FMath::Lerp(FVector(-10.45, 17.14, 133.73), FVector(-7.1, 21.0, 127.6) + Pad, Slide));
	const FVector Hold =
	    FMath::Lerp(ComponentOf(Pose, Finger[0]).GetLocation(), ComponentOf(Pose, Finger[1]).GetLocation(), 0.8);
	const FVector Along = Hold - ComponentOf(Pose, Hand[0]).GetLocation();
	const double Across = FMath::SmoothStep(36.0, 48.0, Frame);
	const FVector Down = FMath::Lerp(FVector(-0.35, -0.15, -1), FVector(-1, -0.35, -0.1), Across);
	const double Heave = FMath::SmoothStep(37.0, 44.0, Frame) - FMath::SmoothStep(44.0, 51.0, Frame);
	const FVector Aim = Crate.TransformVectorNoScale(Down.GetSafeNormal()) + FVector(0.6, -0.7, -0.5) * Heave;
	const FQuat Turn = FQuat::FindBetweenVectors(Along, Aim);
	const double Out = FMath::SmoothStep(35.0, 43.0, Frame) * (1.0 - FMath::SmoothStep(49.0, 59.0, Frame));
	FollowGrip(Pose, 0, FTransform(Turn, Loop - Turn.RotateVector(Hold)), Share, {FVector(1.0, 0.65, 0), Out});

	// The other hand steadies the lower knot before the first lets go.
	if (Slide > 0.0 && Find(Pose, Knuckles[1], Finger))
	{
		const FVector Knot = Crate.TransformPosition(FVector(-8.0, 20.0, 121.0));
		const double Steady = FMath::SmoothStep(47.0, 53.0, Frame) * (1.0 - FMath::SmoothStep(55.0, 59.0, Frame));
		FollowGrip(Pose, 1, FTransform(Knot - ComponentOf(Pose, Finger[1]).GetLocation()), Steady);
	}
}

namespace
{
FTransform PalmOnDoor(const FMurimResidentReach& Reach, const FVector& Shoulder, double Arm, const FVector& ToKnuckle,
                      const FVector& ToTip)
{
	// Fingers that point at the leaf are raised until they lie along it. The palm then faces it.
	const FVector Fingers = ToTip.GetSafeNormal();
	const double Into = Fingers | Reach.Normal;
	// While a pushing hand is still rising, the projected fingers can point straight down and
	// cancel the up vector. Let the clip start the turn and keep the target above the wrist.
	const FVector FlatHand = Fingers - Reach.Normal * Into;
	const double RaiseBy = Reach.bPalmUp ? FMath::Max(0.55 - FlatHand.Z, FMath::Abs(Into)) : FMath::Abs(Into);
	const FVector Along = (FlatHand + FVector::ZAxisVector * RaiseBy).GetSafeNormal();
	FQuat Raise = FQuat::Identity;
	FVector End = Reach.PalmCm;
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
		if (Reach.bPalmUp)
		{
			// Roll from palm to fingertips over the last handspan. A moving leaf can go
			// from within reach to beyond the fingers in just two or three frames.
			if (Pass > 0)
			{
				break;
			}
			Tilt = MostTilt * FMath::SmoothStep(-5.0, 8.0, Short);
			continue;
		}
		if (Short <= 0.0)
		{
			break;
		}
		Tilt = FMath::Min(MostTilt, Tilt + 1.2 * Short / ToTip.Size());
	}
	return FTransform(Raise, End);
}
} // namespace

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
	const double Arm = FVector::Dist(Shoulder, Elbow) + FVector::Dist(Elbow, Wrist);
	const FTransform Palm = PalmOnDoor(Reach, Shoulder, Arm, ToKnuckle, ToTip);
	FVector End = Palm.GetLocation();
	const FQuat Raise = Palm.GetRotation();
	FLimbGoal Limb;
	if (Reach.bLane)
	{
		// A free wrist follows only as far as the shoulder allows. Blending from the leaf
		// itself would first lock the elbow, then fold it abruptly once it came back in range.
		End = Shoulder + (End - Shoulder).GetClampedToMaxSize(Arm * MostReach);
		Limb.SoftCm = 3.5 * Reach.Weight;
	}
	Limb.EndCm = FMath::Lerp(Wrist, End, Reach.Weight);
	const double TurnWeight = Reach.bPalmUp ? FMath::SmoothStep(0.20, 1.0, Reach.Weight) : Reach.Weight;
	Limb.EndTurn = FQuat::Slerp(FQuat::Identity, Raise, TurnWeight) * Hand.GetRotation();
	Limb.Hint = Elbow - 0.5 * (Shoulder + Wrist);
	if (Reach.bLane)
	{
		const FQuat Swing = FQuat::FindBetweenVectors(Wrist - Shoulder, Limb.EndCm - Shoulder);
		Limb.Hint = Swing.RotateVector(Limb.Hint);
	}
	// An arm that goes out to the side past a bundle lets the elbow hang. As the clip has it, it would swing back into
	// the jacket. The mesh faces +Y.
	constexpr double AheadShare = 0.6;
	const double Ahead = (Reach.PalmCm - Shoulder).GetSafeNormal() | FVector::YAxisVector;
	const double Hang = Reach.bLane ? Reach.Weight * (2.0 - Reach.Weight) : FMath::Min(1.0, 2.0 * Reach.Weight);
	const double Aside = FMath::SmoothStep(0.0, 1.0, 1.0 - Ahead / AheadShare) * Hang;
	Limb.Hint = FMath::Lerp(Limb.Hint.GetSafeNormal(), FVector(0.0, 0.35, -1.0).GetSafeNormal(), Aside);
	SolveLimb(Pose, Bones, Limb);
}
