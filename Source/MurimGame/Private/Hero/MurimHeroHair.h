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
 * space. Every point is a way off the combed shape with a speed of its own. Her body only ever changes that speed, and
 * slows the hair before it touches, so no lock can jump from one place to another.
 * The result only turns joints, so no strand can stretch, and nothing but hair joints is touched.
 */
class FMurimHeroHair
{
public:
	static constexpr double StepSec = 1.0 / 120.0;
	static constexpr int32 MaxCapsules = 14;
	static constexpr int32 MaxTouches = 116; // Of one chain in one step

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
		FVector RestCm = FVector::ZeroVector; // Where the clip alone would put it, now and a frame ago
		FVector OldRestCm = FVector::ZeroVector;
		FVector CombCm = FVector::ZeroVector; // The same at this step, and at the one before
		FVector LastCombCm = FVector::ZeroVector;
		FVector OffCm = FVector::ZeroVector; // Away from the combed place after the last step, and after the one before
		FVector EarlierOffCm = FVector::ZeroVector;
		FVector Speed = FVector::ZeroVector;  // Its own, beside what it rides along with
		FVector Behind = FVector::ZeroVector; // The speed of the comb it does not ride along with
		FVector Load = FVector::ZeroVector;
		FVector ShownCm = FVector::ZeroVector;
		FVector OnChest = FVector::ZeroVector; // The combed place as the chest and the waist carry it
		FVector OnWaist = FVector::ZeroVector;
		double ChestShare = 0.0;                                  // The rest is the waist's
		double BackShare = 0.0;                                   // 0 rides with the head, 1 with the back it lies on
		double LengthCm = 0.0;                                    // From the point above
		double ReachCm = 0.0;                                     // From the root, along the lock
		double Depth = 0.0;                                       // 0 at the root, 1 at the tip
		TStaticArray<double, MaxCapsules> Room{InPlace, 0.0};     // Radius of each capsule as this point may feel it
		TStaticArray<double, MaxCapsules> LinkRoom{InPlace, 0.0}; // And as the middle of the link above it may
	};

	struct FChain
	{
		TArray<int32> Bones;
		TArray<FPoint> Points; // One per bone and one for the tip
		TArray<double> Give;   // How far a push on one point carries every other one along. Square, without the root
		FVector TipLocal = FVector::ZeroVector;
		bool bBehind = false; // Combed down the back, so it has no business in front of an arm

		double GiveOf(int32 A, int32 B) const // Both count from the root, which never gives
		{
			return A > 0 && B > 0 ? Give[(A - 1) * (Points.Num() - 1) + B - 1] : 0.0;
		}
	};

	/** Two strands that lie side by side. Her hair is one mass, so they swing together instead of coming apart. */
	struct FLink
	{
		int32 ChainA = INDEX_NONE;
		int32 ChainB = INDEX_NONE;
		int32 Point = 0;
	};

	struct FCapsule
	{
		int32 Bone = INDEX_NONE;
		FVector FromOffset = FVector::ZeroVector; // In the space of the bone
		FVector ToOffset = FVector::ZeroVector;
		double RadiusCm = 0.0;
		bool bArm = false;               // Swings past, and may come between two points
		FVector A = FVector::ZeroVector; // The ends at this step, on their way from the last frame to this one
		FVector B = FVector::ZeroVector;
		FVector LastA = FVector::ZeroVector; // And at the step before
		FVector LastB = FVector::ZeroVector;
		FVector OldA = FVector::ZeroVector;
		FVector OldB = FVector::ZeroVector;
		FVector NewA = FVector::ZeroVector;
		FVector NewB = FVector::ZeroVector;
	};

	/** One place on a chain near her body, and the least speed away from it that keeps it clear. */
	struct FTouch
	{
		FVector Out = FVector::ZeroVector;
		double LeastSpeed = 0.0;
		double Yields = 1.0;
		double Push = 0.0;
		int32 Point = 0;
		bool bLink = false; // Half-way to the point above
	};

	/** The line through both shoulders, facing the way the chest does. */
	struct FShoulderLine
	{
		FVector Ahead = FVector::ForwardVector;
		FVector HeadCm = FVector::ZeroVector; // What the hair turns about
	};

	/** Ends as she stands in the reference pose: ahead, to her right and up. */
	void AddCapsule(const FMurimHeroRig& Rig, const TCHAR* Bone, const FVector& A, const FVector& B, double RadiusCm);
	void Comb(const FMurimHeroRig& Rig);
	FShoulderLine FindShoulders(const FMurimHeroRig& Rig, const TArray<FTransform>& Component) const;
	void AddCapsules(const FMurimHeroRig& Rig);
	void AddChain(const FMurimHeroRig& Rig, const TArray<TPair<int32, int32>>& Joints);
	void FindRooms(FChain& Chain) const;
	static void FindGive(FChain& Chain);
	void FindLinks();
	void LinkPair(int32 A, int32 B);
	void MoveCapsules(const TArray<FTransform>& Component);
	void TakeOver(double Share);
	/** Puts her body and the combed shape where they are at this step. */
	void Place(double Alpha);
	void FindRest(const FMurimHeroRig& Rig, const TArray<FTransform>& Local, TArray<FTransform>& Component);
	/** Moves the combed shape from the head to the back it lies on, without changing its length. */
	void LieOnBack(FChain& Chain, const FTransform& ChestNow, const FTransform& WaistNow) const;
	void SetDown(const FVector& Pull);
	/** Gravity off the upright, for hair the head carries and hair the back does. */
	void FindSag(const FMurimHeroRig& Rig, const TArray<FTransform>& Component);
	/** Acceleration every point feels in component space: air and the body speeding up. */
	FVector FindPull(const FMurimHeroHairInput& Input);
	/** TurnedRad: how far she has turned on the spot in this step, and how fast she turns, in radians a second. */
	void Substep(const FVector& Pull, double TurnedRad, double TurnRate);
	void FindLoads(const FVector& Pull);
	/** What the air does to streaming hair as her shoulders swing from side to side with the stride. */
	FVector FindSway() const;
	/** The sway and the bounce of her steps run down the locks, so their ends do what the top did a moment ago. */
	void RunDown();
	void Swing(FChain& Chain) const;
	/** Her body as limits on the speed of every point near it, met all at once. */
	void KeepClear(FChain& Chain) const;
	void AddTouch(const FChain& Chain, int32 Index, int32 Slot, bool bLink, TStaticArray<FTouch, MaxTouches>& Touches,
	              int32& InOutCount) const;
	void AddFront(const FChain& Chain, int32 Index, TStaticArray<FTouch, MaxTouches>& Touches, int32& InOutCount) const;
	static void Move(FChain& Chain);
	/** Takes every step the time allows, over the part of the body's movement that belongs to it. */
	void CatchUp(const FMurimHeroHairInput& Input);
	void Turn(const FMurimHeroRig& Rig, const FChain& Chain, const TArray<FTransform>& Local,
	          TArray<FTransform>& Component) const;

	TArray<FChain> Chains;
	TArray<FCapsule> Capsules;
	TArray<FLink> Links;
	FShoulderLine Shoulders; // At this step, on its way from the last frame to this one
	FShoulderLine LastShoulders;
	FShoulderLine OldShoulders;
	FShoulderLine NewShoulders;
	int32 Chest = INDEX_NONE;
	int32 Waist = INDEX_NONE;
	FTransform LastToWorld;
	FVector LastSpeed = FVector::ZeroVector; // World
	FVector HeadSag = FVector::ZeroVector;
	FVector BackSag = FVector::ZeroVector;
	FVector AirPull = FVector::ZeroVector; // The part of the pull that comes from her own speed
	FVector Wave[3] = {FVector::ZeroVector, FVector::ZeroVector,
	                   FVector::ZeroVector}; // At the top, half-way, at the end
	double HeadRise = 0.0;                   // How fast her head rises, smoothed
	double Spin = 0.0;                       // How fast she comes round, in radians a second, dying away softly
	double TurnSpeed = 0.0;
	double Turning = 0.0;                    // 1 while she turns to another heading
	double Owed = 0.0;                       // Time that has passed and not been stepped through yet
	double SinceSec = 0.0;                   // Since LastToWorld
	bool bSettled = false;
};
