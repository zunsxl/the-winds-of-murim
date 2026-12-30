#include "Residents/MurimResidentProbe.h"
#include "GameFramework/Actor.h"

namespace
{
constexpr double UpCm = 40.0; // Two risers either way of the body
constexpr double DownCm = 42.0;
constexpr double LevelCm = 0.1; // The floor that the actor stands on, but for rounding
constexpr double OneTreadCm = 1.5;
constexpr double EvenCm = 0.6;      // A paving stone or a ramp. A sill or a riser differs by more
constexpr double MostSlopeCm = 5.0; // From heel to ball
constexpr double HalfSoleCm = 3.0;
constexpr double SinkCm = 0.15; // That much of a sole may be in a stone before all of it stands higher
constexpr int32 PointCount = 4;
} // namespace

struct FMurimResidentProbe::FContact
{
	double AlongCm[PointCount] = {};
	double HeightCm[PointCount] = {};
	bool bMet[PointCount] = {};
	int32 Met = 0;
	double TopCm = -UE_BIG_NUMBER;

	int32 CountAtTop() const
	{
		int32 Count = 0;
		for (int32 Index = 0; Index < PointCount; ++Index)
		{
			Count += bMet[Index] && TopCm - HeightCm[Index] < OneTreadCm ? 1 : 0;
		}
		return Count;
	}
	/** One even plane under heel, middle, ball and toes. */
	bool IsPlane(double& OutRise) const
	{
		if (Met < PointCount)
		{
			return false;
		}
		OutRise = (HeightCm[2] - HeightCm[0]) / (AlongCm[2] - AlongCm[0]);
		for (const int32 Index : {1, 3})
		{
			const double Line = HeightCm[0] + OutRise * (AlongCm[Index] - AlongCm[0]);
			if (FMath::Abs(HeightCm[Index] - Line) > EvenCm)
			{
				return false;
			}
		}
		return FMath::Abs(HeightCm[2] - HeightCm[0]) < MostSlopeCm;
	}
};

FMurimResidentProbe::FMurimResidentProbe(const AActor& Walker)
    : Footing(*Walker.GetWorld(), &Walker), FeetZ(Walker.GetActorLocation().Z)
{
}

double FMurimResidentProbe::HeightAt(const FVector& PlaceCm) const
{
	double Height = 0.0;
	return Footing.SoleMeets(FVector(PlaceCm.X, PlaceCm.Y, FeetZ), UpCm, DownCm, Height) ? Height : FeetZ;
}

FMurimResidentProbe::FContact FMurimResidentProbe::Touch(const FVector& PlaceCm, const FVector& Ahead,
                                                         const FMurimResidentShoe& Shoe) const
{
	FContact Out;
	const double Along[PointCount] = {2.0 - Shoe.HeelBackCm, 0.35 * Shoe.BallAheadCm, Shoe.BallAheadCm,
	                                  Shoe.ToeAheadCm - 2.5};
	for (int32 Index = 0; Index < PointCount; ++Index)
	{
		const FVector At = PlaceCm + Ahead * Along[Index];
		Out.AlongCm[Index] = Along[Index];
		Out.bMet[Index] = Footing.SoleMeets(FVector(At.X, At.Y, FeetZ), UpCm, DownCm, Out.HeightCm[Index]);
		if (Out.bMet[Index])
		{
			++Out.Met;
			Out.TopCm = FMath::Max(Out.TopCm, Out.HeightCm[Index]);
		}
	}
	return Out;
}

double FMurimResidentProbe::ProudCm(const FVector& PlaceCm, const FVector& Ahead, const FMurimResidentShoe& Shoe,
                                    double Rise) const
{
	const FVector Aside(-Ahead.Y, Ahead.X, 0.0);
	double Most = 0.0;
	for (const double Along : {0.5 - Shoe.HeelBackCm, Shoe.BallAheadCm})
	{
		for (const double Side : {-HalfSoleCm, HalfSoleCm})
		{
			const FVector At = PlaceCm + Ahead * Along + Aside * Side;
			double Height = 0.0;
			if (Footing.SoleMeets(FVector(At.X, At.Y, FeetZ), UpCm, DownCm, Height))
			{
				const double Over = Height - PlaceCm.Z - Rise * Along;
				Most = Over < OneTreadCm ? FMath::Max(Most, Over) : Most; // More is a riser or a wall beside it
			}
		}
	}
	return FMath::Max(0.0, Most - SinkCm);
}

FMurimResidentGround FMurimResidentProbe::SoleAt(const FVector& PlaceCm, double AheadDeg,
                                                 const FMurimResidentShoe& Shoe) const
{
	const FVector Ahead = FRotator(0.0, AheadDeg, 0.0).Vector();
	FMurimResidentGround Out;
	Out.PlaceCm = FVector(PlaceCm.X, PlaceCm.Y, FeetZ);
	const FContact Here = Touch(Out.PlaceCm, Ahead, Shoe);
	double Rise = 0.0;
	if (Here.Met == 0)
	{
		return Out;
	}
	if (Here.IsPlane(Rise))
	{
		const double Height = Here.HeightCm[0] - Rise * Here.AlongCm[0];
		const bool bLevel = FMath::Abs(Rise) < 0.004;
		Out.PlaceCm.Z = bLevel && FMath::Abs(Height - FeetZ) < LevelCm ? FeetZ : Height;
		Out.SlopeDeg = bLevel ? 0.0 : FMath::RadiansToDegrees(FMath::Atan(Rise));
		Out.PlaceCm.Z += ProudCm(Out.PlaceCm, Ahead, Shoe, bLevel ? 0.0 : Rise);
		return Out;
	}
	// Over an edge. A little further along the shoe more of it may rest on one tread.
	FContact Best = Here;
	double BestShift = 0.0;
	for (const double Shift : {4.0, -4.0, 8.0, -8.0, 12.0, -12.0})
	{
		const FContact Next = Touch(Out.PlaceCm + Ahead * Shift, Ahead, Shoe);
		if (Next.Met > 0 && Next.CountAtTop() > Best.CountAtTop())
		{
			Best = Next;
			BestShift = Shift;
		}
	}
	Out.PlaceCm += Ahead * BestShift;
	Out.PlaceCm.Z = FMath::Abs(Best.TopCm - FeetZ) < LevelCm ? FeetZ : Best.TopCm;
	Out.PlaceCm.Z += ProudCm(Out.PlaceCm, Ahead, Shoe, 0.0);
	return Out;
}
