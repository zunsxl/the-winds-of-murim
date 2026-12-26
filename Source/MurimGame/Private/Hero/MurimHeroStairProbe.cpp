#include "Hero/MurimHeroStairProbe.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"

namespace
{
constexpr double TraceUpCm = 80.0;
constexpr double TraceDownCm = 95.0;
constexpr double CoarseCm = 25.0;     // Shorter than any tread, so no flight slips between two looks
constexpr double EdgeShare = 0.6;     // A riser shows at least this share of its height between two samples
constexpr int32 RefineSteps = 4;      // 5 cm halved four times
constexpr double LikeDepthShare = 0.3; // Neighbouring treads of one flight differ by less than this
constexpr double LikeRiseShare = 0.4;
constexpr double AheadSec = 0.15;     // The stride starts to change this long before the first riser
constexpr double AheadMinCm = 15.0;
constexpr double AheadMaxCm = 60.0;
constexpr double BehindCm = 12.0;
constexpr double HoldSec = 0.08;      // One bad look at a cluttered tread does not end a flight
} // namespace

void FMurimHeroStairProbe::Reset()
{
	Reading = FMurimHeroStairReading{};
	RiserCount = 0;
	SinceFlightSec = 1.0e3;
}

bool FMurimHeroStairProbe::SampleHeight(const FQuery& Query, double AlongCm, double& OutZ) const
{
	const FVector At = Query.FeetCm + FVector(Query.Direction * AlongCm, 0.0);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroStairProbe), true, Query.Ignored);
	FHitResult Hit;
	if (!Query.World->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, TraceUpCm), At - FVector(0.0, 0.0, TraceDownCm),
	                                           ECC_Pawn, Params, Query.Responses))
	{
		return false;
	}
	OutZ = Hit.ImpactPoint.Z - Query.FeetCm.Z;
	return true;
}

/** A few looks that settle most frames, on level paving. */
bool FMurimHeroStairProbe::IsGroundUneven(const FQuery& Query) const
{
	double Low = TNumericLimits<double>::Max();
	double High = -Low;
	for (double Along = 5.0 - BackCm; Along <= SampleCount * SampleCm - BackCm; Along += CoarseCm)
	{
		double Z = 0.0;
		if (SampleHeight(Query, Along, Z))
		{
			Low = FMath::Min(Low, Z);
			High = FMath::Max(High, Z);
		}
	}
	return High - Low >= 2.0 * EdgeShare * Config.StairMinRiseCm;
}

void FMurimHeroStairProbe::SampleGround(const FQuery& Query)
{
	for (int32 Idx = 0; Idx < SampleCount; ++Idx)
	{
		Found[Idx] = SampleHeight(Query, Idx * SampleCm - BackCm, Heights[Idx]);
	}
}

FMurimHeroStairProbe::FRiser FMurimHeroStairProbe::RefineRiser(const FQuery& Query, int32 Before, int32 After) const
{
	const double Middle = 0.5 * (Heights[Before] + Heights[After]);
	const bool bUp = Heights[After] > Heights[Before];
	double Low = Before * SampleCm - BackCm;
	double High = After * SampleCm - BackCm;
	for (int32 Step = 0; Step < RefineSteps; ++Step)
	{
		double Z = 0.0;
		const double Half = 0.5 * (Low + High);
		const bool bPast = SampleHeight(Query, Half, Z) && (Z > Middle) == bUp;
		(bPast ? High : Low) = Half;
	}
	return FRiser{0.5 * (Low + High), Heights[Before], Heights[After]};
}

void FMurimHeroStairProbe::FindRisers(const FQuery& Query)
{
	RiserCount = 0;
	const double Edge = EdgeShare * Config.StairMinRiseCm;
	for (int32 Idx = 0; Idx + 1 < SampleCount && RiserCount < MaxRisers; ++Idx)
	{
		if (!Found[Idx] || !Found[Idx + 1] || FMath::Abs(Heights[Idx + 1] - Heights[Idx]) < Edge)
		{
			continue;
		}
		// A worn or rounded nosing can spread one riser over two samples.
		const bool bSpread = Idx + 2 < SampleCount && Found[Idx + 2] &&
		                     (Heights[Idx + 2] - Heights[Idx + 1]) * (Heights[Idx + 1] - Heights[Idx]) > 0.0 &&
		                     FMath::Abs(Heights[Idx + 2] - Heights[Idx + 1]) > 1.0;
		const int32 After = Idx + (bSpread ? 2 : 1);
		Risers[RiserCount++] = RefineRiser(Query, Idx, After);
		Idx = After - 1;
	}
}

bool FMurimHeroStairProbe::AreNeighbours(const FRiser& A, const FRiser& B) const
{
	const double Depth = B.AtCm - A.AtCm;
	const double RiseA = FMath::Abs(A.Rise());
	const double RiseB = FMath::Abs(B.Rise());
	const bool bRisesFit = FMath::Min(RiseA, RiseB) >= Config.StairMinRiseCm - 1.0 &&
	                       FMath::Max(RiseA, RiseB) <= Config.StairMaxRiseCm + 1.0;
	return A.Rise() * B.Rise() > 0.0 && bRisesFit && Depth >= Config.StairMinTreadCm && Depth <= Config.StairMaxTreadCm &&
	       FMath::Abs(RiseA - RiseB) <= LikeRiseShare * FMath::Max(RiseA, RiseB);
}

bool FMurimHeroStairProbe::FitFlight(const FQuery& Query, FMurimHeroStairReading& Out) const
{
	const double Ahead = FMath::Clamp(Query.SpeedCmPerSec * AheadSec, AheadMinCm, AheadMaxCm);
	for (int32 First = 0; First + 1 < RiserCount;)
	{
		int32 Last = First;
		while (Last + 1 < RiserCount && AreNeighbours(Risers[Last], Risers[Last + 1]) &&
		       (Last == First || FMath::Abs((Risers[Last + 1].AtCm - Risers[Last].AtCm) -
		                                    (Risers[Last].AtCm - Risers[Last - 1].AtCm)) <=
		                             LikeDepthShare * (Risers[Last].AtCm - Risers[Last - 1].AtCm)))
		{
			++Last;
		}
		if (Last > First && Risers[First].AtCm <= Ahead && Risers[Last].AtCm >= -BehindCm)
		{
			Out.bStairs = true;
			Out.TreadDepthCm = (Risers[Last].AtCm - Risers[First].AtCm) / (Last - First);
			double Rise = 0.0;
			for (int32 Idx = First; Idx <= Last; ++Idx)
			{
				Rise += Risers[Idx].Rise() / (Last - First + 1);
			}
			Out.RiseCm = Rise;
			Out.LineAboveFeetCm = LineHeight(First, Last, Out.TreadDepthCm);
			return true;
		}
		First = FMath::Max(Last, First + 1);
	}
	return false;
}

/** The slope through the middle of every riser also passes through the middle of every tread. */
double FMurimHeroStairProbe::LineHeight(int32 First, int32 Last, double DepthCm) const
{
	double FromAt = Risers[First].AtCm - 0.5 * DepthCm;
	double FromZ = Risers[First].FromZ;
	if (FromAt >= 0.0)
	{
		return FromZ;
	}
	for (int32 Idx = First; Idx <= Last + 1; ++Idx)
	{
		const bool bEnd = Idx > Last;
		const double ToAt = bEnd ? Risers[Last].AtCm + 0.5 * DepthCm : Risers[Idx].AtCm;
		const double ToZ = bEnd ? Risers[Last].ToZ : 0.5 * (Risers[Idx].FromZ + Risers[Idx].ToZ);
		if (ToAt >= 0.0)
		{
			return FMath::Lerp(FromZ, ToZ, -FromAt / FMath::Max(ToAt - FromAt, 1.0));
		}
		FromAt = ToAt;
		FromZ = ToZ;
	}
	return Risers[Last].ToZ;
}

const FMurimHeroStairReading& FMurimHeroStairProbe::Probe(const FQuery& Query)
{
	FMurimHeroStairReading Now;
	bool bFound = false;
	if (Query.World && IsGroundUneven(Query))
	{
		SampleGround(Query);
		FindRisers(Query);
		bFound = FitFlight(Query, Now);
	}
	SinceFlightSec = bFound ? 0.0 : SinceFlightSec + Query.DeltaSeconds;
	if (bFound || SinceFlightSec > HoldSec)
	{
		Reading = Now;
	}
	return Reading;
}
