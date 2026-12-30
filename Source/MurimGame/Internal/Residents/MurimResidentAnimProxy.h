#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "CoreMinimal.h"
#include "Residents/MurimResidentFace.h"
#include "Residents/MurimResidentPlayer.h"

class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;

/** Poses one resident on a worker: the body, then the feet on their places, then neck, head and eyes. */
struct MURIMGAME_API FMurimResidentAnimProxy : public FAnimInstanceProxy
{
	explicit FMurimResidentAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	/** Game thread. False when the mesh has no head joint. */
	bool Prepare(const USkeletalMesh& Mesh, const FMurimResidentEyes& InEyes);

	// Written on the game thread before the pose
	FMurimResidentGazePose Gaze;
	FMurimResidentPlayer::FOutcome Body;
	FMurimResidentRig Rig;
	FMurimResidentReach Reach;
	FTransform Component = FTransform::Identity; // As the game thread saw it when it set the feet

	const FMurimResidentFace& GetFace() const
	{
		return Face;
	}
	/** Puts a shape in use before the first pose. The renderer must never meet the mesh without one. */
	static void KeepShapesInUse(USkeletalMeshComponent& Mesh);
	/** Whole turn of the head from its bind pose into this pose, and the same for the points it carries. */
	static FQuat TurnFor(double StanceYawDeg, double StancePitchDeg, const FMurimResidentGazePose& Gaze);

protected:
	virtual bool Evaluate(FPoseContext& Output) override;
	/** The last stop on the game thread before the component gathers its shapes. */
	virtual void PostUpdate(UAnimInstance* InAnimInstance) const override;

private:
	static constexpr int32 ChainLength = 3;

	void PoseBody(FPoseContext& Output) const;
	void TakeSpares(FCompactPose& Pose, const FCompactPose& Top) const;
	void PlaceFeet(FCompactPose& Pose) const;
	void ReadStance(const FTransform& Head);
	void TurnHead(FCompactPose& Pose) const;
	void AimEyes(const FTransform& Head);

	static constexpr int32 SpareCount = 5;
	int32 Spares[SpareCount] = {INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE, INDEX_NONE};
	int32 Chain[ChainLength] = {INDEX_NONE, INDEX_NONE, INDEX_NONE}; // Mesh joints, from the neck up
	FTransform HeadUnbind = FTransform::Identity;
	FVector LeftBindCm = FVector::ZeroVector;
	FVector RightBindCm = FVector::ZeroVector;
	FMurimResidentLookLimits Limits;
	FMurimResidentFace Face;
};
