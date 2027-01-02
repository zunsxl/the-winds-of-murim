#include "MurimFootpaths.h"
#include "Algo/BinarySearch.h"
#include "Algo/Reverse.h"
#include "Containers/BitArray.h"
#include "Math/Box.h"
#include "Math/IntPoint.h"
#include <tuple>

namespace
{
// The Goldrice road continues to 515 m west of the city origin.
constexpr double FootpathExtentCm = 54000.0;

bool IsFootpathId(const FString& Id)
{
	if (Id.IsEmpty() || Id.Len() > 80)
	{
		return false;
	}
	for (const TCHAR C : Id)
	{
		if (C < '!' || C > '~')
		{
			return false;
		}
	}
	return true;
}

bool IsCartWayValid(const TArray<FVector>& InCartWay)
{
	for (int32 I = 0; I < InCartWay.Num(); ++I)
	{
		if (InCartWay[I].ContainsNaN() || InCartWay[I].GetAbsMax() > FootpathExtentCm ||
		    (I > 0 && FVector::DistSquared2D(InCartWay[I - 1], InCartWay[I]) < 1.0))
		{
			return false;
		}
	}
	return InCartWay.Num() != 1;
}

struct FFootpathVisit
{
	int32 Point;
	double Walked;
	double Estimate;

	bool operator<(const FFootpathVisit& Other) const
	{
		return Estimate == Other.Estimate ? Point < Other.Point : Estimate < Other.Estimate;
	}
};
} // namespace

int32 FMurimFootpathLink::Other(int32 Point) const
{
	return Point == A ? B : Point == B ? A : INDEX_NONE;
}

bool FMurimFootpathObstacle::Intersects(const FVector& From, const FVector& To) const
{
	if (FMath::Min(From.Z, To.Z) > Centre.Z + Extent.Z || FMath::Max(From.Z, To.Z) < Centre.Z - Extent.Z)
	{
		return false;
	}
	const FBox Box(-Extent, Extent);
	const FVector A = (From - Centre).RotateAngleAxis(-YawDeg, FVector::UpVector);
	const FVector B = (To - Centre).RotateAngleAxis(-YawDeg, FVector::UpVector);
	return Box.IsInsideOrOn(A) || Box.IsInsideOrOn(B) || FMath::LineBoxIntersection(Box, A, B, B - A);
}

const TArray<FVector>& FMurimFootpaths::GetPoints() const
{
	return Points;
}

const TArray<FMurimFootpathLink>& FMurimFootpaths::GetLinks() const
{
	return Links;
}

const TMap<FString, int32>& FMurimFootpaths::GetPlaces() const
{
	return Places;
}

const TArray<int32>& FMurimFootpaths::LinksAt(int32 Point) const
{
	static const TArray<int32> Empty;
	return Adjacent.IsValidIndex(Point) ? Adjacent[Point] : Empty;
}

bool FMurimFootpaths::Build(TArray<FVector> InPoints, TArray<FMurimFootpathLink> InLinks, TMap<FString, int32> InPlaces,
                            TArray<FVector> InCartWay, TArray<FMurimFootpathObstacle> InObstacles)
{
	*this = FMurimFootpaths{};
	if (InPoints.Num() < 2 || InPoints.Num() > MaxPoints || InLinks.Num() < InPoints.Num() - 1 ||
	    InLinks.Num() > MaxLinks || InPlaces.IsEmpty() || InPlaces.Num() > MaxPlaces)
	{
		return false;
	}
	for (const auto& Place : InPlaces)
	{
		if (!IsFootpathId(Place.Key) || !InPoints.IsValidIndex(Place.Value))
		{
			return false;
		}
	}
	if (!IsCartWayValid(InCartWay))
	{
		return false;
	}
	CartWay = MoveTemp(InCartWay);
	Obstacles = MoveTemp(InObstacles);
	Points = MoveTemp(InPoints);
	Links = MoveTemp(InLinks);
	Places = MoveTemp(InPlaces);
	if (!IndexPoints() || !IndexObstacles() || !IndexLinks() || !IsConnected())
	{
		*this = FMurimFootpaths{};
		return false;
	}
	return true;
}

bool FMurimFootpaths::IndexPoints()
{
	ByX.Reserve(Points.Num());
	for (int32 I = 0; I < Points.Num(); ++I)
	{
		if (Points[I].ContainsNaN() || Points[I].GetAbsMax() > FootpathExtentCm)
		{
			return false;
		}
		ByX.Add(I);
	}
	// Sorting the secondary coordinates also puts any duplicate positions together.
	ByX.Sort(
	    [this](int32 I, int32 J)
	    {
		    const FVector& A = Points[I];
		    const FVector& B = Points[J];
		    return std::tie(A.X, A.Y, A.Z) < std::tie(B.X, B.Y, B.Z);
	    });
	for (int32 I = 1; I < ByX.Num(); ++I)
	{
		if (Points[ByX[I]] == Points[ByX[I - 1]])
		{
			return false;
		}
	}
	return true;
}

bool FMurimFootpaths::IndexObstacles()
{
	if (Obstacles.Num() > MaxObstacles)
	{
		return false;
	}
	for (const FMurimFootpathObstacle& Box : Obstacles)
	{
		if (Box.Centre.ContainsNaN() || Box.Centre.GetAbsMax() > FootpathExtentCm || Box.Extent.ContainsNaN() ||
		    Box.Extent.GetMin() <= 0.0 || Box.Extent.GetMax() > 1000.0 || !FMath::IsFinite(Box.YawDeg) ||
		    FMath::Abs(Box.YawDeg) > 180.0)
		{
			return false;
		}
		ObstacleReachCm = FMath::Max(ObstacleReachCm, Box.Extent.Size2D());
	}
	Obstacles.Sort([](const FMurimFootpathObstacle& A, const FMurimFootpathObstacle& B)
	               { return A.Centre.X < B.Centre.X; });
	return true;
}

bool FMurimFootpaths::IndexLinks()
{
	TSet<FIntPoint> Seen;
	Seen.Reserve(Links.Num());
	Adjacent.SetNum(Points.Num());
	for (int32 I = 0; I < Links.Num(); ++I)
	{
		const FMurimFootpathLink& Link = Links[I];
		const int32 A = Link.A;
		const int32 B = Link.B;
		if (!Points.IsValidIndex(A) || !Points.IsValidIndex(B) || FVector::DistSquared2D(Points[A], Points[B]) <= 0.0 ||
		    !AllowsWalk(Points[A], Points[B], Link.bCartCrossing))
		{
			return false;
		}
		if (!Link.DoorId.IsEmpty() && (Link.bCartCrossing || Link.DoorId == TEXT("cart") || !IsFootpathId(Link.DoorId)))
		{
			return false;
		}
		bool bDuplicate = false;
		Seen.Add(FIntPoint(FMath::Min(A, B), FMath::Max(A, B)), &bDuplicate);
		if (bDuplicate)
		{
			return false;
		}
		Adjacent[A].Add(I);
		Adjacent[B].Add(I);
	}
	return true;
}

bool FMurimFootpaths::ClearsDressing(const FVector& From, const FVector& To) const
{
	if (From.ContainsNaN() || To.ContainsNaN() || From.GetAbsMax() > FootpathExtentCm ||
	    To.GetAbsMax() > FootpathExtentCm)
	{
		return false;
	}
	const auto X = [](const FMurimFootpathObstacle& Box) { return Box.Centre.X; };
	const int32 First = Algo::LowerBoundBy(Obstacles, FMath::Min(From.X, To.X) - ObstacleReachCm, X);
	const int32 Last = Algo::UpperBoundBy(Obstacles, FMath::Max(From.X, To.X) + ObstacleReachCm, X);
	const double MinY = FMath::Min(From.Y, To.Y) - ObstacleReachCm;
	const double MaxY = FMath::Max(From.Y, To.Y) + ObstacleReachCm;
	for (int32 I = First; I < Last; ++I)
	{
		const auto& Box = Obstacles[I];
		if (Box.Centre.Y >= MinY && Box.Centre.Y <= MaxY && Box.Intersects(From, To))
		{
			return false;
		}
	}

	return true;
}

bool FMurimFootpaths::AllowsWalk(const FVector& From, const FVector& To, bool bCartCrossing) const
{
	if (!ClearsDressing(From, To))
	{
		return false;
	}
	// Both stone tracks and the bridge wheel runs end within 1 m of the centre. Keep the entire body clear.
	constexpr double VergeCm = 100.0 + 30.0;
	const FVector A(From.X, From.Y, 0.0);
	const FVector B(To.X, To.Y, 0.0);
	bool bCrosses = false;
	for (int32 I = 1; I < CartWay.Num(); ++I)
	{
		const FVector& Start = CartWay[I - 1];
		const FVector& End = CartWay[I];
		const FVector C(Start.X, Start.Y, 0.0);
		const FVector D(End.X, End.Y, 0.0);
		FVector Foot, Wheel;
		FMath::SegmentDistToSegmentSafe(A, B, C, D, Foot, Wheel);
		const double Gap = FVector::DistSquared(Foot, Wheel);
		if (Gap >= VergeCm * VergeCm)
		{
			continue;
		}
		const double FeetZ = FMath::Lerp(From.Z, To.Z, FVector::Dist(A, Foot) / FMath::Max(1.0, FVector::Dist(A, B)));
		const double RoadZ = FMath::Lerp(Start.Z, End.Z, FVector::Dist(C, Wheel) / FVector::Dist(C, D));
		if (FMath::Abs(FeetZ - RoadZ) >= 100.0)
		{
			continue; // A different level, e.g. the stair descending below the freight road.
		}
		// Cross straight from verge to verge. At the elbow the boat stair bisects two road directions.
		if (!bCartCrossing || FMath::Abs((B - A).GetSafeNormal() | (D - C).GetSafeNormal()) > 0.55 ||
		    FMath::PointDistToSegmentSquared(A, C, D) < VergeCm * VergeCm ||
		    FMath::PointDistToSegmentSquared(B, C, D) < VergeCm * VergeCm)
		{
			return false;
		}
		bCrosses |= Gap < 1.0;
	}
	return CartWay.IsEmpty() || bCartCrossing == bCrosses;
}

bool FMurimFootpaths::IsConnected() const
{
	TBitArray<> Seen(false, Points.Num());
	TArray<int32> Queue;
	Queue.Reserve(Points.Num());
	Queue.Add(0);
	Seen[0] = true;
	for (int32 I = 0; I < Queue.Num(); ++I)
	{
		const int32 Point = Queue[I];
		for (int32 Link : Adjacent[Point])
		{
			const int32 Next = Links[Link].Other(Point);
			if (!Seen[Next])
			{
				Seen[Next] = true;
				Queue.Add(Next);
			}
		}
	}
	return Queue.Num() == Points.Num();
}

void FMurimFootpaths::Nearby(const FVector& Feet, double RadiusCm, TArray<int32>& OutPoints) const
{
	OutPoints.Reset();
	if (Feet.ContainsNaN() || !FMath::IsFinite(RadiusCm) || RadiusCm < 0.0)
	{
		return;
	}
	const auto X = [this](int32 I) { return Points[I].X; };
	const int32 First = Algo::LowerBoundBy(ByX, Feet.X - RadiusCm, X);
	const int32 End = Algo::UpperBoundBy(ByX, Feet.X + RadiusCm, X);
	const auto DistanceSq = [&](int32 I) { return FVector::DistSquared(Feet, Points[I]); };
	for (int32 I = First; I < End; ++I)
	{
		if (DistanceSq(ByX[I]) <= RadiusCm * RadiusCm)
		{
			OutPoints.Add(ByX[I]);
		}
	}
	OutPoints.Sort(
	    [&](int32 I, int32 J)
	    {
		    const double A = DistanceSq(I);
		    const double B = DistanceSq(J);
		    return A == B ? I < J : A < B;
	    });
}

bool FMurimFootpaths::FindPath(int32 From, int32 To, TArray<int32>& OutLinks, const TSet<int32>& BlockedLinks) const
{
	OutLinks.Reset();
	if (!Points.IsValidIndex(From) || !Points.IsValidIndex(To))
	{
		return false;
	}
	if (From == To)
	{
		return true;
	}

	// A* uses the straight line to the goal as a lower bound. Keep the first route on equal cost.
	TArray<double> Best;
	Best.Init(TNumericLimits<double>::Max(), Points.Num());
	Best[From] = 0.0;
	TArray<int32> Via;
	Via.SetNumUninitialized(Points.Num());
	TArray<FFootpathVisit> Open;
	Open.Add({From, 0.0, 0.0});
	while (!Open.IsEmpty())
	{
		FFootpathVisit Visit;
		Open.HeapPop(Visit, EAllowShrinking::No);
		if (Visit.Walked > Best[Visit.Point])
		{
			continue;
		}
		if (Visit.Point == To)
		{
			for (int32 Point = To; Point != From; Point = Links[Via[Point]].Other(Point))
			{
				OutLinks.Add(Via[Point]);
			}
			Algo::Reverse(OutLinks);
			return true;
		}
		for (int32 Link : Adjacent[Visit.Point])
		{
			const int32 Next = Links[Link].Other(Visit.Point);
			const double Cost = Visit.Walked + FVector::Dist(Points[Visit.Point], Points[Next]);
			if (Cost < Best[Next] && !BlockedLinks.Contains(Link))
			{
				Best[Next] = Cost;
				Via[Next] = Link;
				Open.HeapPush({Next, Cost, Cost + FVector::Dist(Points[Next], Points[To])});
			}
		}
	}
	return false;
}
