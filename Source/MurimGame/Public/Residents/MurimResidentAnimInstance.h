#pragma once

#include "Animation/AnimInstance.h"
#include "CoreMinimal.h"
#include "MurimResidentGazeModel.h"
#include "Residents/MurimResidentFace.h"
#include "MurimResidentAnimInstance.generated.h"

class UAnimSequence;

/** Breathes in the stance clip, blinks and looks (v0.4.0). No Blueprint graph. */
UCLASS(Transient)
class MURIMGAME_API UMurimResidentAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	/** Gives this body its person. Two seeds never blink or breathe together. */
	void Configure(const FMurimResidentEyes& Eyes, uint64 Seed, UAnimSequence* InStance);
	/** A place in the world to look at, such as the hero's eyes. */
	void LookAt(const FVector& PlaceCm);
	void LookAway();
	bool IsAskedToLook() const
	{
		return Target.IsSet();
	}

	/** The finished head and eyes of the last pose. */
	const FMurimResidentFace& GetFace() const;
	const FMurimResidentGazePose& GetGaze() const;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	FMurimResidentGazeInput ReadInput(const FMurimResidentFace& Face) const;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Stance = nullptr;

	FMurimResidentGazeModel Model;
	TOptional<FVector> Target;
};
