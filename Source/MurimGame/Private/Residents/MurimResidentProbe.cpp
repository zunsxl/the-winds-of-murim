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
constexpr double KerbCm = 8.0;      // More beside the shoe is a riser or a plinth. Nobody stands on that with an edge
constexpr double SinkCm = 0.15;     // That much of a sole may be in a stone before all of it stands higher
constexpr double EdgeCm = 0.2;      // In from the back edge. A sole feels 1.5 cm round it, so also behind the heel
constexpr int32 MiddleCount = 4;
constexpr int32 PointCount = 9;
} // namespace

/** What a sole meets: four points along its middle, then the back edge and both sides of heel and ball. */
struct FMurimResidentProbe::FContact
{
	double AlongCm[PointCount] = {};
	double HeightCm[PointCount] = {};
	bool bMet[PointCount] = {};
	int32 MetInTheMiddle = 0;
	double TopCm = -UE_BIG_NUMBER;

	void FindTop()
	{
		for (int32 Index = 0; Index < MiddleCount; ++Index)
		{
			MetInTheMiddle += bMet[Index] ? 1 : 0;
			TopCm = bMet[Index] ? FMath::Max(TopCm, HeightCm[Index]) : TopCm;
		}
		const double Middle = TopCm;
		for (int32 Index = MiddleCount; Index < PointCount; ++Index)
		{
			if (bMet[Index] && HeightCm[Index] < Middle + KerbCm)
			{
				TopCm = FMath::Max(TopCm, HeightCm[Index]);
			}
		}
	}
	/** How much of the middle rests at that height. An edge of the shoe on a stone alone carries nobody. */
	int32 CountAtTop() const
	{
		int32 Count = 0;
		for (int32 Index = 0; Index < MiddleCount; ++Index)
		{
			Count += bMet[Index] && FMath::Abs(TopCm - HeightCm[Index]) < OneTreadCm ? 1 : 0;
		}
		return Count;
	}
	/** The ground over a line from heel to ball, at the point where it stands out most. */
	double OverLine(double Heel, double Rise, int32 First, int32 Last) const
	{
		double Most = -UE_BIG_NUMBER;
		for (int32 Index = First; Index < Last; ++Index)
		{
			const double Over = HeightCm[Index] - Heel - Rise * (AlongCm[Index] - AlongCm[0]);
			Most = bMet[Index] && Over < KerbCm ? FMath::Max(Most, Over) : Most;
		}
		return Most;
	}
	/** One even plane under the middle of the sole, and nothing beside it that is much higher. */
	bool IsPlane(double& OutRise, double& OutProud) const
	{
		if (MetInTheMiddle < MiddleCount)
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
		OutProud = OverLine(HeightCm[0], OutRise, 0, PointCount);
		return FMath::Abs(HeightCm[2] - HeightCm[0]) < MostSlopeCm && OutProud < OneTreadCm;
	}
	/** Over broken ground a sole can also lean from the highest point under the heel to the highest under the ball. */
	bool Leans(double& OutHeel, double& OutRise) const
	{
		if (MetInTheMiddle < MiddleCount)
		{
			return false;
		}
		double Heel = HeightCm[0];
		double Ball = HeightCm[2];
		for (int32 Index = MiddleCount; Index < PointCount; ++Index)
		{
			double& End = Index < 7 ? Heel : Ball;
			End = bMet[Index] && HeightCm[Index] < End + KerbCm ? FMath::Max(End, HeightCm[Index]) : End;
		}
		OutRise = (Ball - Heel) / (AlongCm[2] - AlongCm[0]);
		OutHeel = Heel + FMath::Max(0.0, OverLine(Heel, OutRise, 0, PointCount));
		return FMath::Abs(Ball - Heel) < MostSlopeCm;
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
	const FVector Right(-Ahead.Y, Ahead.X, 0.0);
	const double HeelCm = Shoe.RadiusCm - Shoe.BackCm;
	const double SideCm = 0.75 * Shoe.RadiusCm; // A sole feels 1.5 cm round each point, so this reaches the rim as well
	const double MidCm = 0.5 * (Shoe.HeelAsideCm + Shoe.BallAsideCm);
	const FVector2D Points[PointCount] = {
	    {2.0 - Shoe.HeelBackCm, Shoe.HeelAsideCm},    {0.35 * Shoe.BallAheadCm, MidCm},
	    {Shoe.BallAheadCm, Shoe.BallAsideCm},         {Shoe.ToeAheadCm - 2.5, Shoe.BallAsideCm},
	    {EdgeCm - Shoe.BackCm, Shoe.HeelAsideCm},     {HeelCm, Shoe.HeelAsideCm - SideCm},
	    {HeelCm, Shoe.HeelAsideCm + SideCm},          {Shoe.BallAheadCm, Shoe.BallAsideCm - SideCm},
	    {Shoe.BallAheadCm, Shoe.BallAsideCm + SideCm}};
	FContact Out;
	for (int32 Index = 0; Index < PointCount; ++Index)
	{
		const FVector At = PlaceCm + Ahead * Points[Index].X + Right * Points[Index].Y;
		Out.AlongCm[Index] = Points[Index].X;
		Out.bMet[Index] = Footing.SoleMeets(FVector(At.X, At.Y, FeetZ), UpCm, DownCm, Out.HeightCm[Index]);
	}
	Out.FindTop();
	return Out;
}

FMurimResidentGround FMurimResidentProbe::SoleAt(const FVector& PlaceCm, double AheadDeg,
                                                 const FMurimResidentShoe& Shoe) const
{
	const FVector Ahead = FRotator(0.0, AheadDeg, 0.0).Vector();
	const FVector Outward = FVector(-Ahead.Y, Ahead.X, 0.0) * Shoe.Outward;
	FMurimResidentGround Out;
	Out.PlaceCm = FVector(PlaceCm.X, PlaceCm.Y, FeetZ);
	const FContact Here = Touch(Out.PlaceCm, Ahead, Shoe);
	double Rise = 0.0;
	double Proud = 0.0;
	if (Here.MetInTheMiddle == 0)
	{
		return Out;
	}
	if (Here.IsPlane(Rise, Proud))
	{
		const double Height = Here.HeightCm[0] - Rise * Here.AlongCm[0];
		const bool bLevel = FMath::Abs(Rise) < 0.004;
		Out.PlaceCm.Z = bLevel && FMath::Abs(Height - FeetZ) < LevelCm ? FeetZ : Height;
		Out.PlaceCm.Z += FMath::Max(0.0, Proud - SinkCm);
		Out.SlopeDeg = bLevel ? 0.0 : FMath::RadiansToDegrees(FMath::Atan(Rise));
		return Out;
	}
	// Over an edge. A little to the front, the back or the side more of the shoe may rest on one tread or stone.
	FContact Best = Here;
	FVector BestShift = FVector::ZeroVector;
	for (const FVector2D& Shift :
	     {FVector2D(4.0, 0.0), FVector2D(-4.0, 0.0), FVector2D(0.0, 4.0), FVector2D(8.0, 0.0), FVector2D(-8.0, 0.0),
	      FVector2D(0.0, 8.0), FVector2D(12.0, 0.0), FVector2D(-12.0, 0.0), FVector2D(8.0, 6.0), FVector2D(-8.0, 6.0)})
	{
		const FVector By = Ahead * Shift.X + Outward * Shift.Y;
		const FContact Next = Touch(Out.PlaceCm + By, Ahead, Shoe);
		if (Next.MetInTheMiddle > 0 && Next.CountAtTop() > Best.CountAtTop())
		{
			Best = Next;
			BestShift = By;
		}
	}
	double Heel = 0.0;
	if (Best.CountAtTop() <= MiddleCount / 2 && Here.Leans(Heel, Rise))
	{
		Out.PlaceCm.Z = Heel - Rise * Here.AlongCm[0];
		Out.SlopeDeg = FMath::RadiansToDegrees(FMath::Atan(Rise));
		return Out;
	}
	Out.PlaceCm += BestShift;
	Out.PlaceCm.Z = FMath::Abs(Best.TopCm - FeetZ) < LevelCm ? FeetZ : Best.TopCm;
	return Out;
}
