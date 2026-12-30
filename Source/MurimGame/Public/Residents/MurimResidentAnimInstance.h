#pragma once

#include "Animation/AnimInstance.h"
#include "CoreMinimal.h"
#include "MurimResidentGazeModel.h"
#include "Residents/MurimResidentFace.h"
#include "MurimResidentAnimInstance.generated.h"

class AMurimHeroCharacter;
class UAnimSequence;

/** Blends the stance and walk beneath the head turn, eyes and lids. No Blueprint graph. */
UCLASS(Transient)
class MURIMGAME_API UMurimResidentAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Gives this body its person. Two seeds never blink or breathe together. */
	void Configure(const FMurimResidentEyes& Eyes, uint64 Seed, UAnimSequence* InStance, UAnimSequence* InWalk);
	double GetWalkCycleCm() const
	{
		return WalkCycleCm;
	}
	void SetWalkingSpeed(double SpeedCmPerSec);
	/** Restore the stance at a session boundary even if the pose is no longer ticking. */
	void ResetWalk();
	bool IsStanding() const
	{
		return CyclesPerSec == 0.0 && WalkBlend == 0.0;
	}
	/** A place in the world that stays where it is. */
	void LookAt(const FVector& PlaceCm);
	/** The hero's eyes, read anew for every pose. This body then waits for hers, or its eyes would trail by a frame. */
	void LookAtHero(const AMurimHeroCharacter& InHero);
	void LookAway();
	bool IsAskedToLook() const
	{
		return Hero.IsValid() || Target.IsSet();
	}
	/** Whether eyes and head would arrive at this place from the stance. */
	bool CanLookAt(const FVector& PlaceCm) const;

	/** The finished head and eyes of the last pose. */
	const FMurimResidentFace& GetFace() const;
	const FMurimResidentGazePose& GetGaze() const;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	FMurimResidentGazeInput ReadInput(const FMurimResidentFace& Face, const TOptional<FVector>& PlaceCm) const;
	void LeaveHero();

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Stance = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Walk = nullptr;

	double WalkCycleCm = 0.0;
	double CyclesPerSec = 0.0;
	double WalkBlend = 0.0;
	FMurimResidentGazeModel Model;
	TOptional<FVector> Target;
	TWeakObjectPtr<const AMurimHeroCharacter> Hero;
};
