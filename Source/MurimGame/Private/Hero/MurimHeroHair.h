#pragma once

#include "Containers/StaticArray.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimRig.h"

/** What moves the hair this frame. */
struct FMurimHeroHairInput
{
	FTransform ComponentToWorld;
	FVector WindCmPerSec2 = FVector::ZeroVector;
	double Dt = 0.0; // Zero sets the hair down at rest, as after a teleport
};

/**
 * Loose hair as damped chains of points, one per joint named hair_<chain>_<nn>. Steps at a fixed rate in component
 * space. The result only turns joints, so no strand can stretch, and nothing but hair joints is touched.
 */
class FMurimHeroHair
{
public:
	static constexpr double StepSec = 1.0 / 120.0;
	static constexpr int32 MaxCapsules = 12;

	void Init(const FMurimHeroRig& Rig);
	void Step(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Local,
	          TArray<FTransform>& InOutComponent);
	/** Marks every bone driven by the hair chains (and any descendants) so the poser only recomputes touched locals. */
	void MarkBones(const FMurimHeroRig& Rig, TArray<uint8>& InOutDirty) const;
	int32 ChainCount() const
	{
		return Chains.Num();
	}

private:
	struct FPoint
	{
		FVector AtCm = FVector::ZeroVector;
		FVector LastCm = FVector::ZeroVector;
		FVector ShownCm = FVector::ZeroVector;
		FVector OffCm = FVector::ZeroVector; // Away from the combed place after the last step, and after the one before
		FVector EarlierOffCm = FVector::ZeroVector;
		FVector RestCm = FVector::ZeroVector; // Where the clip alone would put it, now and a frame ago
		FVector OldRestCm = FVector::ZeroVector;
		FVector OnChest = FVector::ZeroVector; // The combed place as the chest and the waist carry it
		FVector OnWaist = FVector::ZeroVector;
		FVector DownChest = FVector::DownVector; // The way down the back, in the space of either
		FVector DownWaist = FVector::DownVector;
		double ChestShare = 0.0;  // The rest is the waist's
		double BackShare = 0.0;   // 0 rides with the head, 1 with the back it lies on
		double MostAhead = 0.0;   // How far in front of the shoulders it is combed
		double LengthCm = 0.0;    // From the point above
		double MostBendRad = 0.0;  // At this point, swing and all
		double MostOffCm = 0.0;    // From the line between its neighbours, at the sharpest bend it may have
		double Depth = 0.0;        // 0 at the root, 1 at the tip
		double BendLimitRad = 0.0; // Precomputed bend limit from Depth
		double CosBendLimit = 1.0; // Cosine of BendLimitRad to skip Acos on unbent links
		TStaticArray<double, MaxCapsules> Room{InPlace, 0.0}; // Radius of each capsule as this point may feel it
		TStaticArray<double, MaxCapsules> RoomSq{InPlace, 0.0};
		TStaticArray<double, MaxCapsules> LinkRoom{InPlace,
		                                           0.0}; // The same for the middle of the link to the point above
		TStaticArray<double, MaxCapsules> LinkRoomSq{InPlace, 0.0};
	};

	struct FChain
	{
		TArray<int32> Bones;
		TArray<FPoint> Points; // One per bone and one for the tip
		FVector TipLocal = FVector::ZeroVector;
		bool bBehind = false; // Combed down the back, so it has no business in front of an arm
	};

	/** Two strands that lie side by side. Her hair is one mass, so they swing together instead of coming apart. */
	struct FLink
	{
		int32 ChainA = INDEX_NONE;
		int32 ChainB = INDEX_NONE;
		int32 Point = 0;
		double ApartCm = 0.0;
	};

	struct FCapsule
	{
		int32 Bone = INDEX_NONE;
		FVector FromOffset = FVector::ZeroVector; // In the space of the bone
		FVector ToOffset = FVector::ZeroVector;
		double RadiusCm = 0.0;
		bool bArm = false;               // Swings past. The hair makes way, but is not combed round it
		FVector A = FVector::ZeroVector; // The ends at this step, on their way from the last frame to this one
		FVector B = FVector::ZeroVector;
		FVector Delta = FVector::ZeroVector; // Precomputed B - A for this substep
		double InvLengthSq = 0.0;            // 1 / |Delta|^2, or 0 when degenerate
		FVector OldA = FVector::ZeroVector;
		FVector OldB = FVector::ZeroVector;
		FVector NewA = FVector::ZeroVector;
		FVector NewB = FVector::ZeroVector;
		FVector NewDelta = FVector::ZeroVector;
		double NewInvLengthSq = 0.0;
	};

	/** The line through both shoulders, facing the way the chest does. */
	struct FShoulderLine
	{
		FVector AtCm = FVector::ZeroVector;
		FVector Ahead = FVector::ForwardVector;
		FVector Right = FVector::RightVector;
	};

	/** Ends as she stands in the reference pose: ahead, to her right and up. */
	void AddCapsule(const FMurimHeroRig& Rig, const TCHAR* Bone, const FVector& A, const FVector& B, double RadiusCm);
	void Comb(const FMurimHeroRig& Rig);
	FShoulderLine FindShoulders(const FMurimHeroRig& Rig, const TArray<FTransform>& Component) const;
	void AddCapsules(const FMurimHeroRig& Rig);
	void AddChain(const FMurimHeroRig& Rig, const TArray<TPair<int32, int32>>& Joints);
	void MoveCapsules(const TArray<FTransform>& Component);
	void TakeOver(double Share);
	void PlaceCapsules(double Alpha);
	void FindRest(const FMurimHeroRig& Rig, const TArray<FTransform>& Local, TArray<FTransform>& Component);
	/** Moves the combed shape from the head to the back it lies on, without changing its length. */
	void LieOnBack(FChain& Chain, const FTransform& ChestNow, const FTransform& WaistNow) const;
	void SetDown();
	/** Acceleration every point feels in component space: air and the body speeding up. Notes the two sags as well. */
	FVector FindPull(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Component);
	void ClearShoulder(FChain& Chain) const;
	void Substep(const FVector& Pull, double RestAlpha, double RestShare);
	void Swing(FChain& Chain, const FVector& Pull, double RestAlpha, double RestShare) const;
	void KeepTogether();
	/** Bends, leash, body and length, over and over until they agree. */
	void Settle(double RestAlpha);
	static void FindBends(FChain& Chain);
	void FindLinks();
	void LinkPair(int32 A, int32 B);
	void Bend(FChain& Chain, int32 Index, double RestAlpha) const;
	/** MoreRad: a push off her body may bend it further than its own swing. */
	void LimitBend(FChain& Chain, int32 Index, double MoreRad = 0.0) const;
	/** However the limits have settled, no point goes further in one step than hair can. A lock never flips over. */
	void SlowDown(FChain& Chain) const;
	/** Lays the combed shape over her back as she bends now: off the skin, and without a corner in any one joint. */
	void Relax(FChain& Chain, const FVector& DownBack) const;
	void PushOut(FPoint& Point, bool bBehind) const;
	/** An arm may also come between two points. Then the lower one makes way. */
	void ClearLink(FPoint& Point, const FPoint& Above, bool bBehind) const;
	/** A soft leash: no lock swings out to an elbow or across her neck, and none of the back comes round in front. */
	void StayNear(FPoint& Point, bool bBehind, double RestAlpha) const;
	/** Takes every step the time allows, over the part of the body's movement that belongs to it. */
	void CatchUp(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Component);
	void Turn(const FMurimHeroRig& Rig, const FChain& Chain, const TArray<FTransform>& Local,
	          TArray<FTransform>& Component) const;

	TArray<FChain> Chains;
	TArray<FCapsule> Capsules;
	TArray<FLink> Links;
	FShoulderLine Shoulders; // At this step, on its way from the last frame to this one
	FShoulderLine OldShoulders;
	FShoulderLine NewShoulders;
	int32 Chest = INDEX_NONE;
	int32 Waist = INDEX_NONE;
	FTransform LastToWorld;
	FVector LastSpeed = FVector::ZeroVector; // World
	FVector HeadSag = FVector::ZeroVector; // Gravity off the upright, for hair the head carries and hair the back does
	FVector BackSag = FVector::ZeroVector;
	double Owed = 0.0;     // Time that has passed and not been stepped through yet
	double SinceSec = 0.0; // Since LastToWorld
	bool bSettled = false;
};
