#pragma once

#include "Containers/StaticArray.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimRig.h"

/**
 * Keeps her hands off her own thighs. The clips clear them, but a leg that is posed for the ground comes up where no
 * clip knows of it: settling after a stop, on a slope, or half-way from one gait to another. The arm then opens at the
 * shoulder by as much as the hand is short of room. Runs once the legs stand.
 *
 * Off her chest as well: two quick changes of clip on top of each other can fold an elbow further than any clip does.
 */
class MURIMGAME_API FMurimHeroArmGuard
{
public:
	void Init(const FMurimHeroRig& Rig);
	/** No time passing puts the arms where they belong at once, as after a teleport. */
	void Step(const FMurimHeroRig& Rig, double Dt, TArray<FTransform>& InOutComponent, TArray<uint8>& InOutDirty);

private:
	/** A place on the hand and how much flesh is around it. */
	struct FSpot
	{
		int32 Bone = INDEX_NONE;
		FVector Offset = FVector::ZeroVector; // In the space of the bone
		double RadiusCm = 0.0;
	};
	struct FArm
	{
		TArray<FSpot> Spots;
		TArray<int32> Bones;   // The upper arm and all it carries
		TArray<int32> Forearm; // The part of them below the elbow
		double OpenDeg = 0.0;
		double OpenSpeed = 0.0;
	};

	/** How far outward the spot must move to clear a thigh. Below zero it has that much room. */
	double ShortCm(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, const FVector& At, double RadiusCm,
	               const FVector& Outward) const;
	void LimitElbow(const FMurimHeroRig& Rig, int32 Side, TArray<FTransform>& InOutComponent,
	                TArray<uint8>& InOutDirty) const;
	double WantedDeg(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, int32 Side,
	                 const FQuat& Ribs) const;

	TStaticArray<FArm, 2> Arms;
	TStaticArray<FVector, 2> ThighFront{InPlace,
	                                    FVector::ZeroVector}; // The way the kneecap faces, in the space of the bone
};
