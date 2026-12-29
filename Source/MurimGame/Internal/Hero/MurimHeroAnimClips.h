#pragma once

#include "Containers/StaticArray.h"
#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimRig.h"

class FJsonValue;

/** Every clip the hero on foot can use. Names match Content/Data/HeroAnimation.json. */
enum class EMurimHeroClip : uint8
{
	Idle,
	IdleShift,
	Walk,
	Jog,
	Sprint,
	StairUpWalk,
	StairUpJog,
	StairUpSprint,
	StairDownWalk,
	StairDownJog,
	StairDownSprint,
	JogStart,
	SprintStart,
	JogStopL,
	JogStopR,
	SprintStopL,
	SprintStopR,
	PivotL,
	PivotR,
	JogStopAirL, // For a foot that is in the air when she stops. It begins with a tenth of a second of the jog
	JogStopAirR,
	JogPivotL, // A reversal out of a jog, which has less to catch than the one out of a sprint
	JogPivotR,
	TurnL90,
	TurnR90,
	TurnL180,
	TurnR180,
	JumpRunL, // One long stride through the air, off the left foot and down on the right one
	JumpRunR,
	JumpRiseStand,
	Fall,
	Land,
	Count
};

inline constexpr int32 GMurimHeroClipCount = static_cast<int32>(EMurimHeroClip::Count);

/** A stretch of a clip with the foot on the ground, in fractions of the clip. A loop's window may pass 1. */
struct FMurimHeroWindow
{
	double Start = 0.0;
	double End = 0.0;
};

/** One row of HeroAnimation.json. */
struct FMurimHeroClipFact
{
	FString Asset;
	bool bListed = false;
	bool bLoop = false;
	double DurationSec = 1.0;
	double SpeedCmPerSec = 0.0;
	double StrideCm = 0.0;
	TArray<FMurimHeroWindow> Planted[2]; // Left, right
};

/** One foot of a loop, measured from the clip. Distances are along the way the hero faces. */
struct FMurimHeroStep
{
	static constexpr int32 Points = 33;

	double Strike = 0.0; // 0 to 1
	double Lift = 0.5;   // After Strike, and may pass 1
	FVector StrikeCm = FVector::ZeroVector;
	double StrikeYawDeg = 0.0;
	double TravelCm = 0.0;                            // Ground covered in one stride
	TStaticArray<double, Points> Reach{InPlace, 0.0}; // Share of the way to the next strike through the swing
	TStaticArray<double, Points> ArcCm{InPlace, 0.0}; // Height over the straight line between lift and strike
	// How far the foot swings off that line, ahead and to the right, and turns away from an even turn, on its way.
	TStaticArray<FVector2D, Points> AsideCm{InPlace, FVector2D::ZeroVector};
	TStaticArray<double, Points> AsideDeg{InPlace, 0.0};
	// How far a sole that rolls from heel to toes is ahead of its place and over the ground, through the contact. In
	// the swing only what is below the ground.
	TStaticArray<FVector2D, Points> StandRollCm{InPlace, FVector2D::ZeroVector};
	TStaticArray<double, Points> SwingRollCm{InPlace, 0.0};
	bool bLevel = false; // The clip walks on level ground. The curves above are for that
};

/** Where the feet are through a clip, measured once when it loads. The hero faces +X here. */
struct MURIMGAME_API FMurimHeroClipFeet
{
	static constexpr int32 Samples = 65;

	bool bMeasured = false;
	TArray<FMurimHeroPrint> Prints[2];
	TArray<double> TurnDeg;    // How far the clip itself has turned the hips. Empty when it does not turn them
	TArray<double> HipsCm;     // Their height
	double LowHipsCm = 0.0;    // At its least
	TArray<double> ReachCm[2]; // From hip to ankle
	FMurimHeroStep Steps[2];

	FMurimHeroPrint PrintAt(int32 Side, double Time01) const;
	double TurnAt(double Time01) const;
	double HipsAt(double Time01) const;
	double ReachAt(int32 Side, double Time01) const;
};

/** Clip facts, what is loaded, and what to play when a clip is missing. */
struct MURIMGAME_API FMurimHeroClipSet
{
	using FSampler = TFunctionRef<void(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal)>;

	FMurimHeroClipFact Facts[GMurimHeroClipCount];
	FMurimHeroClipFeet Feet[GMurimHeroClipCount];
	bool bLoaded[GMurimHeroClipCount] = {}; // Found, and good enough to use once it has been measured
	FString Refusals[GMurimHeroClipCount];  // Why a clip that was found is not used

	/** Reads and checks the facts. False leaves the set empty and logs why once. */
	bool LoadFacts(const FString& OverrideFullPath = FString());
	/** Measures the feet of every loaded clip. */
	void Measure(const FMurimHeroRig& Rig, FSampler Sampler);
	int32 CountInUse() const;
	/** One line for each clip the hero has to do without: its name, and whether it is missing or why it was refused. */
	void ListUnused(TArray<FString>& OutLines) const;
	bool Has(EMurimHeroClip Clip) const
	{
		return Clip != EMurimHeroClip::Count && bLoaded[static_cast<int32>(Clip)];
	}
	/** The clip itself, or the nearest loaded one. Count means the reference pose. */
	EMurimHeroClip Resolve(EMurimHeroClip Clip) const;
	const FMurimHeroClipFact& Fact(EMurimHeroClip Clip) const
	{
		return Facts[static_cast<int32>(Clip)];
	}
	const FMurimHeroClipFeet& FeetOf(EMurimHeroClip Clip) const
	{
		return Feet[static_cast<int32>(Clip)];
	}

	static const TCHAR* NameOf(EMurimHeroClip Clip);
	static EMurimHeroClip FromName(const FString& Name);

private:
	bool ReadRow(const TSharedPtr<FJsonValue>& Value, FString& OutReason);
	void ClearFacts();
	/** Leaves out a clip that does not belong on this mesh, with one line that says why. */
	void Refuse(EMurimHeroClip Clip, const FString& Reason);
	void MeasureClip(const FMurimHeroRig& Rig, EMurimHeroClip Clip, FSampler Sampler);
	void MeasureStep(EMurimHeroClip Clip, int32 Side);
};
