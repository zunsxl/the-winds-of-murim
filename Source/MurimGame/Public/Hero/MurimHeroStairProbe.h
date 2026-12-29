#pragma once

#include "CollisionQueryParams.h"
#include "CoreMinimal.h"
#include "MurimHeroTypes.h"

class AActor;
class UWorld;

/** A flight found under the hero, along the direction of travel. */
struct MURIMGAME_API FMurimHeroStairReading
{
	bool bStairs = false;
	double TreadDepthCm = 0.0;
	double RiseCm = 0.0; // Per tread. Positive when the hero is going up
	/** Height of the even slope through the middle of the visible treads, here, above the given feet. Before and after
	 * that slope it is the ground under them, because near a riser the round base of the body hangs on its rim. */
	double LineAboveFeetCm = 0.0;
	/** Where that slope begins and ends along the way, from the feet: half a tread before the first and after the last
	 * riser in sight. Beyond them the ground is what it is. */
	double LineFromCm = 0.0;
	double LineToCm = 0.0;
	double LineSlope = 0.0;                // Its rise per centimetre here. Uneven steps have a different one each
	FVector2D Way = FVector2D::ZeroVector; // Along which all of this was read
	int32 Treads = 0;                      // Regular ones in sight

	/** How much of a move from the feet along the way lies on the slope. Negative for a move back. */
	double OnLineCm(double MovedCm) const
	{
		const double On =
		    FMath::Min(FMath::Max(MovedCm, 0.0), LineToCm) - FMath::Max(FMath::Min(MovedCm, 0.0), LineFromCm);
		return bStairs && On > 0.0 ? FMath::Sign(MovedCm) * On : 0.0;
	}
	/** The round base of the body touches the first or last riser from here. */
	bool IsNearLine() const
	{
		return bStairs && LineFromCm < NearLineCm && LineToCm > -NearLineCm;
	}
	static constexpr double NearLineCm = 40.0;
};

/**
 * Finds stairs from the ground ahead and behind (v0.3.0). It traces the visible triangles, because house porches and
 * indoor flights have one sloping collision surface under their treads. A ramp has no risers, so it is never a stair.
 * Game thread. Does not allocate.
 */
class MURIMGAME_API FMurimHeroStairProbe
{
public:
	void Configure(const FMurimHeroMovementConfig& InConfig)
	{
		Config = InConfig;
		bHasCachedQuery = false;
		bHasFailedBeside = false;
		LastQueryWorld.Reset();
		LastQueryIgnored.Reset();
	}
	void Reset();

	struct FQuery
	{
		const UWorld* World = nullptr;
		const AActor* Ignored = nullptr;
		FCollisionResponseParams Responses; // The capsule's own, so the probe finds what the body can stand on
		FVector FeetCm = FVector::ZeroVector;
		FVector2D Direction = FVector2D(1.0, 0.0); // Unit length
		double SpeedCmPerSec = 0.0;
		double DeltaSeconds = 0.0;
	};
	const FMurimHeroStairReading& Probe(const FQuery& Query);
	const FMurimHeroStairReading& GetReading() const
	{
		return Reading;
	}

private:
	static constexpr double BackCm = 80.0;
	static constexpr double SampleCm = 5.0;
	static constexpr int32 SampleCount = 55; // From 80 cm behind to 190 cm ahead
	static constexpr int32 FeetSample = 16;
	static constexpr int32 MaxRisers = 16;

	struct FRiser
	{
		double AtCm = 0.0; // Along the direction from the feet
		double FromZ = 0.0;
		double ToZ = 0.0;
		double Rise() const
		{
			return ToZ - FromZ;
		}
	};

	bool SampleHeight(const FQuery& Query, double AlongCm, double& OutZ) const;
	bool CanReuseCachedQuery(const FQuery& Query) const;
	bool CanReuseMovingQuery(const FQuery& Query) const;
	bool IsGroundUneven(const FQuery& Query);
	void SampleGround(const FQuery& Query, bool bReuseCoarse = false);
	void BridgeSlits();
	bool IsRecentFailedBeside(const FQuery& Query, const FVector& RiserWorldCm) const;
	bool GoesOn(int32 From, double Sign) const;
	void FindRisers(const FQuery& Query);
	FRiser RefineRiser(const FQuery& Query, int32 Before, int32 After) const;
	int32 EndOfFlight(int32 First, FMurimHeroStairReading& Out) const;
	bool IsNextStep(int32 Idx, int32 End, double DepthCm) const;
	bool FitFlight(const FQuery& Query, FMurimHeroStairReading& Out) const;
	bool FindBeside(const FQuery& Query, double SideCm, const FRiser (&Known)[2], double& OutShiftCm);
	bool GoesOnBeside(const FQuery& Query);
	bool AreNeighbours(const FRiser& A, const FRiser& B) const;
	double LineHeight(int32 First, int32 Last, double DepthCm, double AtCm) const;
	void CarryOn(const FQuery& Query);

	FMurimHeroMovementConfig Config;
	FMurimHeroStairReading Reading;
	double Heights[SampleCount] = {}; // Above the feet
	bool Found[SampleCount] = {};
	FRiser Risers[MaxRisers];
	int32 RiserCount = 0;
	double SinceFlightCm = 1.0e3;
	FVector LastFeetCm = FVector::ZeroVector;
	FVector LastQueryFeetCm = FVector::ZeroVector;
	FVector2D LastQueryDir = FVector2D(1.0, 0.0);
	double LastQuerySpeedCmPerSec = 0.0;
	TWeakObjectPtr<const UWorld> LastQueryWorld;
	TWeakObjectPtr<const AActor> LastQueryIgnored;
	bool bHasCachedQuery = false;
	FVector LastFailedBesideFeetCm = FVector::ZeroVector;
	FVector LastFailedBesideRiserWorldCm = FVector::ZeroVector;
	FVector2D LastFailedBesideDir = FVector2D(1.0, 0.0);
	bool bHasFailedBeside = false;
};
