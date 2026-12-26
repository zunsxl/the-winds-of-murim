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

	void Init(const FMurimHeroRig& Rig);
	void Step(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Local,
	          TArray<FTransform>& InOutComponent);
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
		FVector RestCm = FVector::ZeroVector; // Where the clip alone would put it, now and a frame ago
		FVector OldRestCm = FVector::ZeroVector;
		double LengthCm = 0.0;                      // From the point above
		double Depth = 0.0;                         // 0 at the root, 1 at the tip
		TStaticArray<double, 6> Room{InPlace, 0.0}; // Radius of each capsule as this point may feel it
	};

	struct FChain
	{
		TArray<int32> Bones;
		TArray<FPoint> Points; // One per bone and one for the tip
		FVector TipLocal = FVector::ZeroVector;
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
		int32 From = INDEX_NONE;
		int32 To = INDEX_NONE;
		FVector FromOffset = FVector::ZeroVector; // In the space of the From bone
		FVector ToOffset = FVector::ZeroVector;
		double RadiusCm = 0.0;
		FVector A = FVector::ZeroVector; // The ends at this step, on their way from the last frame to this one
		FVector B = FVector::ZeroVector;
		FVector OldA = FVector::ZeroVector;
		FVector OldB = FVector::ZeroVector;
		FVector NewA = FVector::ZeroVector;
		FVector NewB = FVector::ZeroVector;
	};

	void AddCapsule(const FMurimHeroRig& Rig, const TCHAR* From, const TCHAR* To, double RadiusCm);
	void AddCapsules(const FMurimHeroRig& Rig);
	void AddChain(const FMurimHeroRig& Rig, const TArray<TPair<int32, int32>>& Joints);
	void MoveCapsules(const TArray<FTransform>& Component);
	void PlaceCapsules(double Alpha);
	void FindRest(const FMurimHeroRig& Rig, const TArray<FTransform>& Local, TArray<FTransform>& Component);
	void SetDown();
	/** Acceleration every point feels in component space: air, the body speeding up, and gravity off the upright. */
	FVector FindPull(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Component);
	void Substep(const FVector& Pull, double RestAlpha, double RestShare);
	void Swing(FChain& Chain, const FVector& Pull, double RestAlpha, double RestShare) const;
	void KeepTogether();
	void FindLinks();
	void LinkPair(int32 A, int32 B);
	void Bend(FChain& Chain, int32 Index, double RestAlpha) const;
	void PushOut(FPoint& Point) const;
	void Turn(const FMurimHeroRig& Rig, const FChain& Chain, const TArray<FTransform>& Local,
	          TArray<FTransform>& Component) const;

	TArray<FChain> Chains;
	TArray<FCapsule> Capsules;
	TArray<FLink> Links;
	FTransform LastToWorld;
	FVector LastSpeed = FVector::ZeroVector; // World
	double Owed = 0.0;
	bool bSettled = false;
};
