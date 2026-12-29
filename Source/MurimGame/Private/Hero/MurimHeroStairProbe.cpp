#include "Hero/MurimHeroStairProbe.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

namespace
{
constexpr double TraceUpCm = 80.0;
constexpr double TraceDownCm = 95.0;
constexpr double CoarseCm = 25.0; // Shorter than any tread, so no flight slips between two looks
constexpr int32 CoarseStep = 5;   // CoarseCm / SampleCm (25 / 5), so coarse samples land on exact fine indices
constexpr double IdleSpeedCmPerSec = 1.0;
constexpr double IdleDistSqCm = 0.5 * 0.5;
constexpr double IdleDirDot = 0.999;
constexpr double MoveReuseFlatXYCm = 8.0;
constexpr double MoveReuseStairXYCm = 6.0;
constexpr double MoveReuseEndXYCm = 2.5;
constexpr double MoveReuseMaxZCm = 4.0;
constexpr double MoveReuseDirDot = 0.997564; // cos(4 deg)
constexpr double MoveReuseSpeedJumpCmPerSec = 50.0;
constexpr double FineRefineDeltaCm = 3.5;
constexpr double FailedBesideReuseXYCm = 20.0;
constexpr double FailedBesideDirDot = 0.990268; // cos(8 deg)
constexpr double FailedBesideRiserSameCm = 10.0;
constexpr double EdgeShare = 0.6;     // A riser shows at least this share of its height between two samples
constexpr int32 RefineSteps = 4;      // 5 cm halved four times
constexpr double MinGoodShare = 0.5;  // At least this much of a flight has to look like regular treads
constexpr double MissedTreads = 2.4;  // One riser may be too worn to see
constexpr int32 MaxSpread = 3;        // Samples that a worn riser can take
constexpr double WornRiseShare = 1.2; // Worn or buried steps in the city are up to this much over the highest rise
constexpr double EndStepShare =
    0.7;                            // The end step of a flight is at least this much of a full one, a paving joint less
constexpr int32 PlainTreads = 3;    // This many in a row are a flight, even in the narrow signal tower
constexpr double SlitCm = 12.0;     // Joints between stones are up to 8 cm deep, the gap behind a low platform 16
constexpr double NearSideCm = 40.0; // Shorter runs are porches, 2.7 m wide, so one side always goes on this far
constexpr double FarSideCm = 80.0;
constexpr double AlikeShare = 0.3;
constexpr double SameTreadCm = 4.0;
constexpr double SameGroundCm = 8.0;
constexpr double MostSlant = 1.75; // A flight taken at up to 60 degrees
constexpr double StraightCm = 10.0;
constexpr double AheadSec = 0.22; // The stride starts to change this long before the first riser
constexpr double AheadMinCm = 15.0;
constexpr double AheadMaxCm = 130.0;
constexpr double BehindCm = 12.0;
constexpr double HoldCm = 18.0; // A bad look at a cluttered tread does not end a flight
} // namespace

void FMurimHeroStairProbe::Reset()
{
	Reading = FMurimHeroStairReading{};
	RiserCount = 0;
	SinceFlightCm = 1.0e3;
	bHasCachedQuery = false;
	bHasFailedBeside = false;
	LastQueryWorld.Reset();
	LastQueryIgnored.Reset();
}

bool FMurimHeroStairProbe::CanReuseMovingQuery(const FQuery& Query) const
{
	if ((Reading.bStairs && SinceFlightCm > 0.0) || FMath::Abs(Query.FeetCm.Z - LastQueryFeetCm.Z) >= MoveReuseMaxZCm ||
	    FVector2D::DotProduct(Query.Direction, LastQueryDir) <= MoveReuseDirDot ||
	    FMath::Abs(Query.SpeedCmPerSec - LastQuerySpeedCmPerSec) >= MoveReuseSpeedJumpCmPerSec)
	{
		return false;
	}
	const bool bNearFlightEnd = Reading.bStairs && (Reading.LineFromCm > -10.0 || Reading.LineToCm < 20.0);
	const double MaxXY = bNearFlightEnd ? MoveReuseEndXYCm : (Reading.bStairs ? MoveReuseStairXYCm : MoveReuseFlatXYCm);
	return FVector::DistSquared2D(Query.FeetCm, LastQueryFeetCm) < MaxXY * MaxXY;
}

bool FMurimHeroStairProbe::CanReuseCachedQuery(const FQuery& Query) const
{
	if (!bHasCachedQuery || !Query.World || LastQueryWorld.Get() != Query.World ||
	    LastQueryIgnored.Get() != Query.Ignored)
	{
		return false;
	}
	if (Query.SpeedCmPerSec < IdleSpeedCmPerSec)
	{
		return LastQuerySpeedCmPerSec < IdleSpeedCmPerSec &&
		       FVector::DistSquared(Query.FeetCm, LastQueryFeetCm) < IdleDistSqCm &&
		       FVector2D::DotProduct(Query.Direction, LastQueryDir) > IdleDirDot;
	}
	return CanReuseMovingQuery(Query);
}

bool FMurimHeroStairProbe::SampleHeight(const FQuery& Query, double AlongCm, double& OutZ) const
{
	const FVector At = Query.FeetCm + FVector(Query.Direction * AlongCm, 0.0);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MurimHeroStairProbe), true, Query.Ignored);
	FHitResult Hit;
	if (!Query.World->LineTraceSingleByChannel(Hit, At + FVector(0.0, 0.0, TraceUpCm),
	                                           At - FVector(0.0, 0.0, TraceDownCm), ECC_Pawn, Params, Query.Responses))
	{
		return false;
	}
	OutZ = Hit.ImpactPoint.Z - Query.FeetCm.Z;
	return true;
}

/** A few looks that settle most frames, on level paving. Writes coarse indices so SampleGround can reuse them. */
bool FMurimHeroStairProbe::IsGroundUneven(const FQuery& Query)
{
	static_assert(CoarseStep * SampleCm == CoarseCm);
	double Low = TNumericLimits<double>::Max();
	double High = -Low;
	for (int32 Idx = 1; Idx < SampleCount; Idx += CoarseStep)
	{
		Found[Idx] = SampleHeight(Query, Idx * SampleCm - BackCm, Heights[Idx]);
		if (Found[Idx])
		{
			Low = FMath::Min(Low, Heights[Idx]);
			High = FMath::Max(High, Heights[Idx]);
		}
	}
	return High - Low >= 2.0 * EdgeShare * Config.StairMinRiseCm;
}

void FMurimHeroStairProbe::SampleGround(const FQuery& Query, bool bReuseCoarse)
{
	// Pass 1: 10 cm even-stride sweep (reusing coarse samples from IsGroundUneven when available).
	for (int32 Idx = 0; Idx < SampleCount; Idx += 2)
	{
		if (!bReuseCoarse || (Idx % CoarseStep) != 1)
		{
			Found[Idx] = SampleHeight(Query, Idx * SampleCm - BackCm, Heights[Idx]);
		}
	}
	// Pass 2: insert 5 cm odd samples only where the 10 cm bracket drops, climbs steeply, or missed ground.
	for (int32 Idx = 1; Idx < SampleCount; Idx += 2)
	{
		if (bReuseCoarse && (Idx % CoarseStep) == 1)
		{
			continue;
		}
		const bool bSmoothSpan = Idx + 1 < SampleCount && Found[Idx - 1] && Found[Idx + 1] &&
		                         FMath::Abs(Heights[Idx + 1] - Heights[Idx - 1]) < FineRefineDeltaCm;
		if (bSmoothSpan)
		{
			Heights[Idx] = 0.5 * (Heights[Idx - 1] + Heights[Idx + 1]);
			Found[Idx] = true;
		}
		else
		{
			Found[Idx] = SampleHeight(Query, Idx * SampleCm - BackCm, Heights[Idx]);
		}
	}
	BridgeSlits();
}

void FMurimHeroStairProbe::BridgeSlits()
{
	// Her foot spans a slit between two stones, so one sample that fell into it is no ground. A deeper gap is a real
	// one.
	for (int32 Idx = 1; Idx + 1 < SampleCount; ++Idx)
	{
		const double Rim = FMath::Min(Heights[Idx - 1], Heights[Idx + 1]);
		if (!Found[Idx - 1] || !Found[Idx + 1])
		{
			continue;
		}
		// With level ground on both sides it may be as deep as it likes.
		const bool bLevel = FMath::Abs(Heights[Idx - 1] - Heights[Idx + 1]) <= SameTreadCm;
		if (bLevel || (Found[Idx] && Rim - Heights[Idx] <= SlitCm))
		{
			Heights[Idx] = Found[Idx] ? FMath::Max(Heights[Idx], Rim) : Rim;
			Found[Idx] = true;
		}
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

/** True if the ground goes on the same way from this sample to the next. */
bool FMurimHeroStairProbe::GoesOn(int32 From, double Sign) const
{
	return From >= 0 && From + 1 < SampleCount && Found[From] && Found[From + 1] &&
	       Sign * (Heights[From + 1] - Heights[From]) > 1.0;
}

void FMurimHeroStairProbe::FindRisers(const FQuery& Query)
{
	RiserCount = 0;
	const double Edge = EdgeShare * Config.StairMinRiseCm;
	for (int32 Idx = 0; Idx + 1 < SampleCount && RiserCount < MaxRisers; ++Idx)
	{
		const double Change = Heights[Idx + 1] - Heights[Idx];
		if (!Found[Idx] || !Found[Idx + 1] || FMath::Abs(Change) < Edge)
		{
			continue;
		}
		// A worn or rounded nosing can spread one riser over several samples.
		const double Sign = Change > 0.0 ? 1.0 : -1.0;
		const bool bFarFromLast = RiserCount == 0 || (Idx - 2) * SampleCm - BackCm > Risers[RiserCount - 1].AtCm;
		const int32 Before = bFarFromLast && GoesOn(Idx - 1, Sign) ? Idx - 1 : Idx;
		int32 After = Idx + 1;
		while (After - Before < MaxSpread && GoesOn(After, Sign))
		{
			++After;
		}
		Risers[RiserCount++] = RefineRiser(Query, Before, After);
		Idx = After - 1;
	}
}

bool FMurimHeroStairProbe::AreNeighbours(const FRiser& A, const FRiser& B) const
{
	const double Depth = B.AtCm - A.AtCm;
	const double RiseA = FMath::Abs(A.Rise());
	const double RiseB = FMath::Abs(B.Rise());
	// Joints in the paving are up to 7.5 cm high, real steps 10 cm or more. The least rise lies between them, with no
	// slack.
	const bool bRisesFit = FMath::Min(RiseA, RiseB) >= Config.StairMinRiseCm &&
	                       FMath::Max(RiseA, RiseB) <= WornRiseShare * Config.StairMaxRiseCm;
	return A.Rise() * B.Rise() > 0.0 && bRisesFit && Depth >= Config.StairMinTreadCm && Depth <= Config.StairMaxTreadCm;
}

/** Follows risers of one direction from First, which has to start a regular tread. A gap of a missed riser is allowed,
 * a landing is not. The flight ends at its last regular tread: a paving joint or a jar next to it is not part of it. */
int32 FMurimHeroStairProbe::EndOfFlight(int32 First, FMurimHeroStairReading& Out) const
{
	int32 End = First;
	double Depths = 0.0;
	double Rises = 0.0;
	for (int32 Idx = First; Idx + 1 < RiserCount && Risers[Idx].Rise() * Risers[Idx + 1].Rise() > 0.0; ++Idx)
	{
		const double Depth = Risers[Idx + 1].AtCm - Risers[Idx].AtCm;
		const double Usual = Out.Treads > 0 ? Depths / Out.Treads : Config.StairMaxTreadCm;
		if (AreNeighbours(Risers[Idx], Risers[Idx + 1]) && Depth <= 1.5 * Usual)
		{
			++Out.Treads;
			Depths += Depth;
			Rises += 0.5 * (Risers[Idx].Rise() + Risers[Idx + 1].Rise());
			End = Idx + 1;
		}
		else if (Out.Treads == 0 || Depth > MissedTreads * Usual)
		{
			break;
		}
	}
	if (Out.Treads > 0)
	{
		Out.bStairs = Depths >= MinGoodShare * (Risers[End].AtCm - Risers[First].AtCm);
		Out.TreadDepthCm = Depths / Out.Treads;
		Out.RiseCm = Rises / Out.Treads;
	}
	return End;
}

/** A worn or half buried step at either end still belongs to the flight if it lies one tread away. */
bool FMurimHeroStairProbe::IsNextStep(int32 Idx, int32 End, double DepthCm) const
{
	return Idx >= 0 && Idx < RiserCount && Risers[Idx].Rise() * Risers[End].Rise() > 0.0 &&
	       FMath::Abs(Risers[Idx].Rise()) >=
	           FMath::Max(EndStepShare * FMath::Abs(Risers[End].Rise()), Config.StairMinRiseCm) &&
	       FMath::Abs(FMath::Abs(Risers[Idx].AtCm - Risers[End].AtCm) - DepthCm) <= AlikeShare * DepthCm;
}

bool FMurimHeroStairProbe::FitFlight(const FQuery& Query, FMurimHeroStairReading& Out) const
{
	const double Ahead = FMath::Clamp(Query.SpeedCmPerSec * AheadSec, AheadMinCm, AheadMaxCm);
	for (int32 First = 0; First + 1 < RiserCount;)
	{
		FMurimHeroStairReading Flight;
		const int32 Last = EndOfFlight(First, Flight);
		const int32 From = IsNextStep(First - 1, First, Flight.TreadDepthCm) ? First - 1 : First;
		const int32 To = IsNextStep(Last + 1, Last, Flight.TreadDepthCm) ? Last + 1 : Last;
		if (Flight.bStairs && Risers[From].AtCm <= Ahead && Risers[To].AtCm >= -BehindCm)
		{
			Out = Flight;
			Out.Way = Query.Direction;
			Out.LineFromCm = Risers[From].AtCm - 0.5 * Out.TreadDepthCm;
			Out.LineToCm = Risers[To].AtCm + 0.5 * Out.TreadDepthCm;
			const bool bBeside = (Out.LineFromCm > 0.0 || Out.LineToCm < 0.0) && Found[FeetSample];
			const double Here = LineHeight(From, To, Out.TreadDepthCm, 0.0);
			Out.LineAboveFeetCm = bBeside ? Heights[FeetSample] : Here;
			// Over about the next move
			const double Next = FMath::Max(1.0, Query.SpeedCmPerSec * Query.DeltaSeconds);
			const double OnLine = Out.OnLineCm(Next);
			Out.LineSlope = OnLine > 0.01 ? (LineHeight(From, To, Out.TreadDepthCm, Next) - Here) / OnLine
			                              : Out.RiseCm / Out.TreadDepthCm;
			return true;
		}
		First = FMath::Max(Last, First + 1);
	}
	return false;
}

/** The slope through the middle of every riser also passes through the middle of every tread. */
double FMurimHeroStairProbe::LineHeight(int32 First, int32 Last, double DepthCm, double AtCm) const
{
	double FromAt = Risers[First].AtCm - 0.5 * DepthCm;
	double FromZ = Risers[First].FromZ;
	if (FromAt >= AtCm)
	{
		return FromZ;
	}
	for (int32 Idx = First; Idx <= Last + 1; ++Idx)
	{
		const bool bEnd = Idx > Last;
		const double ToAt = bEnd ? Risers[Last].AtCm + 0.5 * DepthCm : Risers[Idx].AtCm;
		const double ToZ = bEnd ? Risers[Last].ToZ : 0.5 * (Risers[Idx].FromZ + Risers[Idx].ToZ);
		if (ToAt >= AtCm)
		{
			return FMath::Lerp(FromZ, ToZ, (AtCm - FromAt) / FMath::Max(ToAt - FromAt, 1.0));
		}
		FromAt = ToAt;
		FromZ = ToZ;
	}
	return Risers[Last].ToZ;
}

/** Finds the two known risers, by their heights, along a line beside the first. OutShiftCm is how far along they moved.
 */
bool FMurimHeroStairProbe::FindBeside(const FQuery& Query, double SideCm, const FRiser (&Known)[2], double& OutShiftCm)
{
	FQuery Beside = Query;
	Beside.FeetCm += FVector(FVector2D(-Query.Direction.Y, Query.Direction.X) * SideCm, 0.0);
	if (!IsGroundUneven(Beside))
	{
		return false;
	}
	SampleGround(Beside, true);
	FindRisers(Beside);
	// The tread between the two risers has to be the same one. The ground at either end may be a street with its
	// joints.
	const auto IsLike = [&Known](const FRiser& First, const FRiser& Second)
	{
		return FMath::Abs(First.ToZ - Known[0].ToZ) <= SameTreadCm &&
		       FMath::Abs(Second.FromZ - Known[1].FromZ) <= SameTreadCm &&
		       FMath::Abs(First.FromZ - Known[0].FromZ) <= SameGroundCm &&
		       FMath::Abs(Second.ToZ - Known[1].ToZ) <= SameGroundCm;
	};
	const double Depth = Known[1].AtCm - Known[0].AtCm;
	for (int32 Idx = 0; Idx + 1 < RiserCount; ++Idx)
	{
		const double Shift = Risers[Idx].AtCm - Known[0].AtCm;
		const double OtherDepth = Risers[Idx + 1].AtCm - Risers[Idx].AtCm;
		if (IsLike(Risers[Idx], Risers[Idx + 1]) && FMath::Abs(OtherDepth - Depth) <= AlikeShare * Depth &&
		    FMath::Abs(Shift) <= MostSlant * FMath::Abs(SideCm))
		{
			OutShiftCm = Shift;
			return true;
		}
	}
	return false;
}

bool FMurimHeroStairProbe::IsRecentFailedBeside(const FQuery& Query, const FVector& RiserWorldCm) const
{
	return bHasFailedBeside &&
	       FVector::DistSquared2D(Query.FeetCm, LastFailedBesideFeetCm) < FailedBesideReuseXYCm * FailedBesideReuseXYCm &&
	       FVector2D::DotProduct(Query.Direction, LastFailedBesideDir) > FailedBesideDirDot &&
	       FVector::DistSquared(RiserWorldCm, LastFailedBesideRiserWorldCm) <
	           FailedBesideRiserSameCm * FailedBesideRiserSameCm;
}

/** Two stones in a row can look like two treads. A flight also goes on to one side, in straight lines. */
bool FMurimHeroStairProbe::GoesOnBeside(const FQuery& Query)
{
	int32 Nearest = INDEX_NONE;
	for (int32 Idx = 0; Idx + 1 < RiserCount; ++Idx)
	{
		if (AreNeighbours(Risers[Idx], Risers[Idx + 1]) &&
		    (Nearest == INDEX_NONE || FMath::Abs(Risers[Idx].AtCm) < FMath::Abs(Risers[Nearest].AtCm)))
		{
			Nearest = Idx;
		}
	}
	if (Nearest == INDEX_NONE)
	{
		return false;
	}
	const FRiser Known[2] = {Risers[Nearest], Risers[Nearest + 1]};
	const FVector RiserWorldCm = Query.FeetCm + FVector(Query.Direction * Known[0].AtCm, Known[0].FromZ);
	if (IsRecentFailedBeside(Query, RiserWorldCm))
	{
		return false;
	}
	for (const double Side : {1.0, -1.0})
	{
		double Near = 0.0;
		double Far = 0.0;
		if (FindBeside(Query, Side * NearSideCm, Known, Near) && FindBeside(Query, Side * FarSideCm, Known, Far) &&
		    FMath::Abs(Far - Near * FarSideCm / NearSideCm) <= StraightCm)
		{
			bHasFailedBeside = false;
			return true;
		}
	}
	bHasFailedBeside = true;
	LastFailedBesideFeetCm = Query.FeetCm;
	LastFailedBesideDir = Query.Direction;
	LastFailedBesideRiserWorldCm = RiserWorldCm;
	return false;
}

/** A reading that is kept without a new look at the flight still moves past the feet. */
void FMurimHeroStairProbe::CarryOn(const FQuery& Query)
{
	const double Moved = FVector2D(Query.FeetCm - LastFeetCm) | Reading.Way;
	Reading.LineAboveFeetCm += Reading.OnLineCm(Moved) * Reading.LineSlope - (Query.FeetCm.Z - LastFeetCm.Z);
	Reading.LineFromCm -= Moved;
	Reading.LineToCm -= Moved;
}

const FMurimHeroStairReading& FMurimHeroStairProbe::Probe(const FQuery& Query)
{
	if (CanReuseCachedQuery(Query))
	{
		if (Reading.bStairs)
		{
			CarryOn(Query);
		}
		LastFeetCm = Query.FeetCm;
		return Reading;
	}
	FMurimHeroStairReading Now;
	bool bFound = false;
	if (Query.World && IsGroundUneven(Query))
	{
		SampleGround(Query, true);
		FindRisers(Query);
		bFound = FitFlight(Query, Now) && (Reading.bStairs || Now.Treads >= PlainTreads || GoesOnBeside(Query));
	}
	SinceFlightCm = bFound ? 0.0 : SinceFlightCm + Query.SpeedCmPerSec * Query.DeltaSeconds;
	if (bFound || SinceFlightCm > HoldCm)
	{
		Reading = bFound ? Now : FMurimHeroStairReading{};
	}
	else if (Reading.bStairs)
	{
		CarryOn(Query);
	}
	LastFeetCm = Query.FeetCm;
	bHasCachedQuery = Query.World != nullptr;
	if (bHasCachedQuery)
	{
		LastQueryFeetCm = Query.FeetCm;
		LastQueryDir = Query.Direction;
		LastQuerySpeedCmPerSec = Query.SpeedCmPerSec;
		LastQueryWorld = Query.World;
		LastQueryIgnored = Query.Ignored;
	}
	return Reading;
}
