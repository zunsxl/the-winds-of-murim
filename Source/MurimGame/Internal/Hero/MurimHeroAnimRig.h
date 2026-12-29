#pragma once

#include "CoreMinimal.h"

/** Where a foot stands: the ground point under the ball, and how the foot leans over it. */
struct FMurimHeroPrint
{
	FVector BallCm = FVector::ZeroVector;
	double YawDeg = 0.0;
	double PitchDeg = 0.0; // Toes up is positive. Heel up is negative
	double RollDeg = 0.0;
};

/** One leg of the skeleton, with the sole measured from the reference pose. */
struct MURIMGAME_API FMurimHeroLeg
{
	int32 Thigh = INDEX_NONE;
	int32 Calf = INDEX_NONE;
	int32 Foot = INDEX_NONE;
	int32 Ball = INDEX_NONE;
	TArray<int32> Followers; // Every other bone under the thigh, parents first

	double ThighCm = 0.0;
	double CalfCm = 0.0;
	FQuat FlatFromFoot = FQuat::Identity; // Foot bone rotation when the foot stands flat and points along +X
	FQuat FlatFromBall = FQuat::Identity; // The same for the toe joint
	FVector BallFromAnkle = FVector::ZeroVector;
	FVector HeelFromAnkle = FVector::ZeroVector;
	FVector ThighHinge = FVector::RightVector; // The axis the knee bends about, in the space of each bone
	FVector CalfHinge = FVector::RightVector;

	double LengthCm() const
	{
		return ThighCm + CalfCm;
	}
	/** The print of a foot bone. The heel carries the print while the toes are up, the ball at any other time. */
	FMurimHeroPrint PrintOf(const FTransform& FootBone, const FVector& Normal) const;
	FTransform FootOf(const FMurimHeroPrint& Print, const FVector& Normal) const;
	/** Pitch of the toes against the ground. */
	double ToePitchDeg(const FQuat& BallBone, const FVector& Normal) const;
};

/**
 * Names, parents and reference pose of the hero's skeleton. Poses are plain arrays indexed like the mesh's bones,
 * parents before children, so the solvers and their tests need no assets.
 */
struct MURIMGAME_API FMurimHeroRig
{
	static constexpr double ToeAheadCm = 6.5;   // Past the ball
	static constexpr double HeelBehindCm = 5.5; // Past the ankle
	static constexpr double HeelToBallCm = 16.0;
	static constexpr double HipsLeanShare = 0.3; // Of the trunk's lean. More would lift one hip off its leg

	TArray<FName> Names;
	TArray<int32> Parents;
	TArray<FTransform> RefLocal;
	TArray<FTransform> RefComponent;
	TArray<bool> UnderPelvis;
	TArray<bool> OverHips; // The spine and everything it carries
	TArray<bool> InArms;   // From the collarbones to the fingers
	int32 TrunkFoot() const
	{
		return Lead.IsEmpty() ? INDEX_NONE : Lead[0];
	}
	/** Which way a bone is turned in the component, from the poses of its parents. */
	FQuat TurnOf(int32 Bone, const TArray<FTransform>& Local) const;
	double ForwardYawDeg = 0.0; // Which way the reference pose faces in component space
	int32 Pelvis = INDEX_NONE;
	int32 Head = INDEX_NONE;
	int32 Neck = INDEX_NONE;
	TArray<int32> Lead;    // Spine and neck from the bottom up. They share the torso's lead
	FMurimHeroLeg Legs[2]; // Left, right
	int32 UpperArms[2] = {INDEX_NONE, INDEX_NONE};
	int32 LowerArms[2] = {INDEX_NONE, INDEX_NONE};
	int32 Hands[2] = {INDEX_NONE, INDEX_NONE};
	int32 Fingers[2] = {INDEX_NONE, INDEX_NONE}; // The end of the longest
	int32 Chest = INDEX_NONE;                    // The top of the spine, which carries both arms
	TArray<double> LeadLeanShare; // How much of the trunk's lean each of Lead has. The neck takes it off again

	/** False when a bone the solvers need is missing. The rig is then only good for the reference pose. */
	bool Build(const TArray<FName>& InNames, const TArray<int32>& InParents, const TArray<FTransform>& InRefLocal);
	bool IsUsable() const
	{
		return bUsable;
	}
	int32 Num() const
	{
		return Parents.Num();
	}
	int32 Find(const TCHAR* Name) const
	{
		return Names.IndexOfByKey(FName(Name));
	}
	void ToComponent(const TArray<FTransform>& Local, TArray<FTransform>& OutComponent) const;

private:
	void MarkRegions();
	void FindHinges();
	void ShareLean();
	bool BuildLeg(int32 Side, const TCHAR* Suffix);
	void FindFollowers(FMurimHeroLeg& Leg) const;
	bool bUsable = false;
};

namespace MurimHeroMath
{
/** A critically damped spring, exact for any time step. Value moves to rest at zero. */
MURIMGAME_API void DecaySpring(double& InOutValue, double& InOutVelocity, double HalfLifeSec, double Dt);
MURIMGAME_API void DecaySpring(FVector& InOutValue, FVector& InOutVelocity, double HalfLifeSec, double Dt);
MURIMGAME_API FQuat YawQuat(double YawDeg);
MURIMGAME_API double YawOf(const FVector& Direction);
/** 0 to 1 with no speed at either end. */
MURIMGAME_API double Ease(double Alpha);
/** The share of what is left that a move from one progress to the next covers. */
MURIMGAME_API double StepShare(double Previous, double Now);
} // namespace MurimHeroMath
