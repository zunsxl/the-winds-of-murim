#pragma once

#include "BonePose.h"
#include "CoreMinimal.h"
#include "MurimResidentStepModel.h"

class UAnimSequence;
class USkeletalMesh;

/** What a pose says about one sole, in body space: X ahead, Y to the person's own right, the ground at 0. */
struct FMurimResidentSole
{
	FMurimResidentPrint Print;
	double PitchDeg = 0.0;
	double LiftCm = 0.0;
};

/** Where the palm of one hand has to be, in the space of the mesh component. */
struct FMurimResidentReach
{
	bool bLeft = false;
	bool bLane = false;
	bool bPalmUp = false; // A push onto a flat leaf, after the raised hand turns towards it
	double Weight = 0.0;
	FVector PalmCm = FVector::ZeroVector;
	FVector Normal = FVector::ZeroVector; // Off the leaf, towards the person
};

/**
 * Legs and arms of one resident between the clip and the world. The stance has both soles flat, so it says what flat
 * means for this shoe. Fixed after Read, so the worker may use it.
 */
struct MURIMGAME_API FMurimResidentRig
{
	/** False when a leg joint is missing. The person then stands as the clip has them. */
	bool Read(const USkeletalMesh& Mesh, const UAnimSequence& Stance, int32 Id);
	/** The walk's own heel strike shows where the heel meets the ground. */
	void FitHeel(int32 Side, const FTransform& Foot);

	/** Foot and ball as a pose has them in component space. */
	FMurimResidentSole ReadSole(int32 Side, const FTransform& Foot, const FTransform& Ball) const;
	FVector HipOf(int32 Side, const FTransform& Thigh) const;
	/** Foot, then ball, for a sole of the step model. Component is where the mesh stands in the world. */
	void Place(int32 Side, const FMurimResidentFootPose& Pose, const FTransform& Component, FTransform& Foot,
	           FTransform& Ball) const;
	void SolveLeg(FCompactPose& Pose, int32 Side, const FMurimResidentFootPose& Goal, const FTransform& Component,
	              bool bBed) const;
	/** What the hip lacks to reach a planted sole once the body stands Shift further on. Zero in reach. */
	FVector Lacks(const FCompactPose& Pose, int32 Side, const FMurimResidentFootPose& Goal, const FTransform& Component,
	              const FVector& ShiftCm) const;
	void SolveArm(FCompactPose& Pose, const FMurimResidentReach& Reach) const;
	void FitCrate(const USkeletalMesh& Mesh, const UAnimSequence& PutOn);
	void FitSilk(const USkeletalMesh& Mesh);
	void GatherSilk(FCompactPose& Pose, const FVector& Up, double Cuff, const FVector2D& DrapeCm) const;
	void TakeRope(FCompactPose& Pose, const FTransform& Crate, double Frame) const;
	void BraceOnBed(FCompactPose& Pose, const FVector& At, double Share, const FVector& Lift) const;
	void SettlePorter(FCompactPose& Pose, double Share) const;
	void InspectThread(FCompactPose& Pose, double AngleDeg, double DropCm) const;
	void TuckLeg(FCompactPose& Pose, int32 Side, double Share, double LowerHeelCm) const;
	struct FGripHint
	{
		FVector Direction;
		double Weight;
		FVector RollAxis = FVector::ZeroVector;
	};
	static FQuat TurnGrip(const FQuat& From, const FQuat& To, double Share, const FVector& RollAxis);
	void FollowGrip(FCompactPose& Pose, int32 Side, const FTransform& Motion, double Share,
	                FGripHint Hint = {FVector::ZeroVector, 0.0}) const;

	const FMurimResidentShoe& GetShoe(int32 Side) const
	{
		return Legs[Side].Shoe;
	}
	bool IsReady() const
	{
		return bReady;
	}
	static FTransform ComponentOf(const FCompactPose& Pose, FCompactPoseBoneIndex Bone);
	/** One joint of a clip in component space, straight from the sequence. */
	static FTransform SampleJoint(const UAnimSequence& Clip, int32 Joint, double Seconds);

	enum EJoint : int32
	{
		Thigh,
		Calf,
		Foot,
		Ball,
		JointCount
	};
	int32 JointOf(int32 Side, EJoint Joint) const
	{
		return Legs[Side].Joints[Joint];
	}

private:
	static void ReadOutline(int32 Id, int32 Side, const FVector& Ankle, FMurimResidentShoe& Shoe);
	void Brace(FCompactPose& Pose, double Frame) const;
	struct FLeg
	{
		int32 Joints[JointCount] = {INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE};
		FTransform Foot = FTransform::Identity; // Flat, in the stance
		FTransform Ball = FTransform::Identity;
		FVector Ahead = FVector::YAxisVector; // Along the shoe, component space
		FMurimResidentShoe Shoe;
	};
	struct FLimbGoal
	{
		FVector EndCm;
		FQuat EndTurn;
		FVector Hint;                          // The way the middle joint points
		FVector AheadCm = FVector::ZeroVector; // A knee never bends against this
		double SoftCm = 0.0;
	};
	static void SolveLimb(FCompactPose& Pose, const FCompactPoseBoneIndex (&Bones)[3], const FLimbGoal& Goal);
	static bool Find(const FCompactPose& Pose, TConstArrayView<int32> Joints, FCompactPoseBoneIndex* Out);

	FLeg Legs[2];
	struct FFinger
	{
		int32 Joint;
		FQuat Hook;
	};
	TArray<FFinger> CrateGrip;
	int32 Sash[3] = {INDEX_NONE, INDEX_NONE, INDEX_NONE};
	int32 LeftCuff[2] = {INDEX_NONE, INDEX_NONE};
	TArray<int32> KneeFolds;
	TArray<int32> ShinFolds;
	int32 Arms[2][3] = {{INDEX_NONE, INDEX_NONE, INDEX_NONE}, {INDEX_NONE, INDEX_NONE, INDEX_NONE}};
	int32 Knuckles[2][2] = {{INDEX_NONE, INDEX_NONE}, {INDEX_NONE, INDEX_NONE}}; // And the last joint of that finger
	bool bReady = false;
};
