#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimLean.h"

class IMurimHeroFloor;

/** What of her comes first to a wall, in the finished pose: ahead of her middle, to her right and over the ground. */
struct FMurimHeroReach
{
	FVector FaceCm = FVector::ZeroVector;
	FVector KneeCm[2] = {FVector::ZeroVector, FVector::ZeroVector};
	FVector HandCm[2] = {FVector::ZeroVector, FVector::ZeroVector};
};

/** Where she is and how she goes on. */
struct FMurimHeroWayOn
{
	FVector RootCm = FVector::ZeroVector;
	double FacingYawDeg = 0.0;
	double Rise = 0.0; // How steep the ground is that she goes over
	double Dt = 0.0;
};

/**
 * Keeps her out of a wall she runs up to. Her body stops there, but every clip leans the way it went and reaches ahead
 * of it. So her hips go back a little, her trunk comes up and an arm draws in, by as much as is needed and no more.
 * Reads the last pose and the wall ahead. Game thread.
 */
class MURIMGAME_API FMurimHeroGiveWay
{
public:
	void Reset()
	{
		*this = FMurimHeroGiveWay{};
	}
	/** Adds to what her trunk and arms do already. */
	void Step(const FMurimHeroReach& Last, const FMurimHeroWayOn& Way, const IMurimHeroFloor& Floor,
	          FMurimHeroLeanNow& InOutLean);

private:
	struct FPart
	{
		double MostSoonCm = 5.0; // Further on in a moment, at most
		double LooksOnCm = 60.0;
		double AheadCm = 0.0; // Where it would be if it gave no way
		double RoomCm = -1.0; // To the wall, one step ago. Negative while there was none
		bool bKnown = false;
	};
	struct FWay
	{
		void Follow(double Want, double GivesHalfLifeSec, double Dt);
		double Now = 0.0;
		double Speed = 0.0;
	};
	/** How much too far ahead it will be in a moment. */
	double OverCm(FPart& Part, const FVector& AtCm, double AheadCm) const;

	FPart Face;
	FPart Knees[2] = {{10.0, 0.0}, {10.0, 0.0}}; // The quickest of them, and only the hips can take one back
	FPart Hands[2] = {{9.0, 60.0},
	                  {9.0, 60.0}}; // Low arms come forward faster. Any more and a steep bank looks like a wall
	FWay HipsCm;
	FWay TrunkDeg;
	FWay ArmsDeg[2];
	// Of this step
	const IMurimHeroFloor* Ground = nullptr;
	double Dt = 0.0;
	FVector Root = FVector::ZeroVector;
	FVector Ahead = FVector::ForwardVector;
	FVector Along = FVector::ForwardVector; // The same, but over the ground
};
