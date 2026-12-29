#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimCore.h"

class UAnimSequence;
class UMurimHeroAnimInstance;
class USkeletalMesh;

/**
 * Floors as the player sees them: traces the drawn triangles, not the sloping hulls under some stairs. Walls as her
 * body meets them.
 */
class MURIMGAME_API FMurimHeroWorldFloor final : public IMurimHeroFloor
{
public:
	/** bOnPiece lets her feet stand on the furniture she is stepping off. At any other time it is not a floor. */
	FMurimHeroWorldFloor(const UWorld* InWorld, const AActor* InHero, bool bInOnPiece)
	    : World(InWorld), Hero(InHero), bOnPiece(bInOnPiece)
	{
	}
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
	                     FVector& OutNormal) const override;
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm, double RadiusCm) const override;

private:
	bool Trace(const FVector& From, const FVector& To, FHitResult& OutHit) const;

	const UWorld* World;
	const AActor* Hero;
	bool bOnPiece;
};

/** Carries one frame from the game thread to the worker and back. All hero pose state lives here. */
struct MURIMGAME_API FMurimHeroAnimProxy : public FAnimInstanceProxy
{
	explicit FMurimHeroAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	/** Builds the rig and measures the clips. Game thread. */
	void Prepare(const USkeletalMesh* Mesh, const TArray<TObjectPtr<UAnimSequence>>& Sequences, bool bHasFacts);

	FMurimHeroAnimCore Core;

protected:
	virtual bool Evaluate(FPoseContext& Output) override;
};
