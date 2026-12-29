#pragma once

#include "Containers/StaticArray.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimRig.h"

/**
 * Keeps her hands off her own thighs. The clips clear them, but a leg that is posed for the ground comes up where no
 * clip knows of it: settling after a stop, on a slope, or half-way from one gait to another. The arm then opens at the
 * shoulder by as much as the hand is short of room. Runs once the legs stand.
 *
 * A hand swings down on a raised thigh by up to 10 cm a frame. So the guard goes by where hand and thigh are about to
 * be, and the arm is open by the time they meet.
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

	/** The line down the middle of a thigh, a little ahead of the bone. */
	struct FThigh
	{
		FVector HipCm = FVector::ZeroVector;
		FVector KneeCm = FVector::ZeroVector;
	};
	/** Where hands and thighs are, in the space of the component. */
	struct FPlaces
	{
		TStaticArray<FThigh, 2> Thighs;
		TStaticArray<TArray<FVector>, 2> Spots;
	};

	void FindPlaces(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, FPlaces& Out) const;
	/** How far outward the spot must move to clear a thigh. Below zero it has that much room. */
	static double ShortCm(const FThigh& Thigh, const FVector& AtCm, double RadiusCm, const FVector& Outward);
	void LimitElbow(const FMurimHeroRig& Rig, int32 Side, TArray<FTransform>& InOutComponent,
	                TArray<uint8>& InOutDirty) const;
	/** As it will be when hand and thighs have gone on for this many of their last steps. */
	double WantedDeg(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, int32 Side, const FQuat& Ribs,
	                 double Steps) const;

	TStaticArray<FArm, 2> Arms;
	FPlaces Here;
	FPlaces Earlier;
	bool bHasEarlier = false;
	TStaticArray<FVector, 2> ThighFront{InPlace,
	                                    FVector::ZeroVector}; // The way the kneecap faces, in the space of the bone
};
