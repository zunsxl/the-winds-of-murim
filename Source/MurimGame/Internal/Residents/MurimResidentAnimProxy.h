#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "CoreMinimal.h"
#include "Residents/MurimResidentFace.h"

class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;

/** Poses one resident on a worker. Both the stance and the walk carry the turn of the neck, head and eyes. */
struct MURIMGAME_API FMurimResidentAnimProxy : public FAnimInstanceProxy
{
	explicit FMurimResidentAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	/** Game thread. False when the mesh has no head joint. */
	bool Prepare(const USkeletalMesh& Mesh, const FMurimResidentEyes& InEyes, const UAnimSequence* InStance,
	             const UAnimSequence* InWalk);

	// Written on the game thread before the pose
	FMurimResidentGazePose Gaze;
	double StanceSec = 0.0;
	double WalkPhase = 0.0;
	double WalkWeight = 0.0;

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

	void ReadStance(const FTransform& Head);
	void TurnHead(FCompactPose& Pose) const;
	void AimEyes(const FTransform& Head);
	FTransform ComponentOf(const FCompactPose& Pose, FCompactPoseBoneIndex Bone) const;

	const UAnimSequence* Stance = nullptr; // The instance keeps it alive
	const UAnimSequence* Walk = nullptr;
	int32 Chain[ChainLength] = {INDEX_NONE, INDEX_NONE, INDEX_NONE}; // Mesh joints, from the neck up
	FTransform HeadUnbind = FTransform::Identity;
	FVector LeftBindCm = FVector::ZeroVector;
	FVector RightBindCm = FVector::ZeroVector;
	FMurimResidentLookLimits Limits;
	FMurimResidentFace Face;
};
