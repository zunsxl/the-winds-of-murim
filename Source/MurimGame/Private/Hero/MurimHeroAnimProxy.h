#pragma once

#include "Animation/AnimInstanceProxy.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimCore.h"

class UAnimSequence;
class UMurimHeroAnimInstance;
class USkeletalMesh;

/** Floors as the player sees them: traces the drawn triangles, not the sloping hulls under some stairs. */
class FMurimHeroWorldFloor final : public IMurimHeroFloor
{
public:
	FMurimHeroWorldFloor(const UWorld* InWorld, const AActor* InHero) : World(InWorld), Hero(InHero) {}
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
	                     FVector& OutNormal) const override;
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm) const override;

private:
	bool Trace(const FVector& From, const FVector& To, FHitResult& OutHit) const;

	const UWorld* World;
	const AActor* Hero;
};

/** Carries one frame from the game thread to the worker and back. All hero pose state lives here. */
struct FMurimHeroAnimProxy : public FAnimInstanceProxy
{
	explicit FMurimHeroAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	/** Builds the rig and measures the clips. Game thread. */
	void Prepare(const USkeletalMesh* Mesh, const TArray<TObjectPtr<UAnimSequence>>& Sequences, bool bHasFacts);

	FMurimHeroAnimCore Core;

protected:
	virtual bool Evaluate(FPoseContext& Output) override;
};
