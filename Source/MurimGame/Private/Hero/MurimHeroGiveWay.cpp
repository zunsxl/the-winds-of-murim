#include "Hero/MurimHeroGiveWay.h"
#include "Hero/MurimHeroFeet.h"

namespace
{
constexpr double GKeptOutCm = 30.0; // Her body is 34 round, so nothing nearer than this can be in a wall
constexpr double GBodyCm = 34.0;
constexpr double GRoomCm = 4.0;    // Left between her and the wall
constexpr double GBallCm = 5.0;    // Of what looks for the wall
constexpr double GAsideCm = 26.0;  // Further out it would start in a wall beside her
constexpr double GPoseSec = 0.045; // The pose is a frame old and giving way takes time
constexpr double GWallSec = 0.08;  // She sees it coming
constexpr double GHipsShare = 0.4;
constexpr double GMostHipsCm = 9.0;
constexpr double GKneePerHips = 0.6;  // The foot stands, so a knee comes back by less than the hips do
constexpr double GFaceLeverCm = 42.0; // Of the lean, which the hips have less of than the chest
constexpr double GHandLeverCm = 28.0;
constexpr double GMostTrunkDeg = 22.0;
constexpr double GMostArmDeg = 40.0;
constexpr double GGivesHalfLifeSec = 0.018;
constexpr double GHipsHalfLifeSec = 0.01;
constexpr double GComesBackHalfLifeSec = 0.09;
constexpr double GOpenAheadMarginCm = 12.0;
constexpr double GOpenAheadMaxRise = 0.08;
constexpr double GOpenAheadMinZCm = 56.0; // Strictly inside movement FindWall capsule [50.15, 180.15] cm with 5 cm ball
constexpr double GOpenAheadMaxZCm = 174.0;

double DegFor(double Cm, double LeverCm, double MostDeg)
{
	return FMath::Min(MostDeg, FMath::RadiansToDegrees(FMath::Atan(FMath::Max(0.0, Cm) / LeverCm)));
}

double CmFor(double Deg, double LeverCm)
{
	return LeverCm * FMath::Tan(FMath::DegreesToRadians(Deg));
}
} // namespace

void FMurimHeroGiveWay::FWay::Follow(double Want, double GivesHalfLifeSec, double Dt)
{
	double Off = Now - Want;
	MurimHeroMath::DecaySpring(Off, Speed, Off < 0.0 ? GivesHalfLifeSec : GComesBackHalfLifeSec, Dt);
	Now = FMath::Max(0.0, Want + Off);
	if (Want <= 0.0 && Now < 1.0e-3)
	{
		Now = Speed = 0.0; // As the clips have it, to the last digit
	}
}

double FMurimHeroGiveWay::OverCm(FPart& Part, const FVector& AtCm, double AheadCm) const
{
	const double Goes = Part.bKnown ? (AheadCm - Part.AheadCm) / Dt : 0.0;
	const double Soon = AheadCm + FMath::Clamp(Goes * GPoseSec, 0.0, Part.MostSoonCm);
	Part.AheadCm = AheadCm;
	Part.bKnown = true;
	const double NeedCm = Soon + GRoomCm;
	if (NeedCm <= GKeptOutCm)
	{
		Part.RoomCm = -1.0;
		return 0.0;
	}
	const FVector Right(-Ahead.Y, Ahead.X, 0.0);
	const FVector From = Root + Right * FMath::Clamp(AtCm.Y, -GAsideCm, GAsideCm) + FVector(0.0, 0.0, AtCm.Z);
	const double FarCm = NeedCm + Part.LooksOnCm;
	const double EndZRel = AtCm.Z + Along.Z * FarCm;
	const bool bProvenOpen = OpenAheadCm >= FarCm + GOpenAheadMarginCm && Part.RoomCm < 0.0 &&
	                         FMath::Abs(Rise) < GOpenAheadMaxRise && AtCm.Z >= GOpenAheadMinZCm &&
	                         EndZRel >= GOpenAheadMinZCm && AtCm.Z <= GOpenAheadMaxZCm && EndZRel <= GOpenAheadMaxZCm;
	if (bProvenOpen)
	{
		return 0.0;
	}
	const double Slant = Along.Size();
	const double Room = Ground->ClearLength(From, From + Along * FarCm, GBallCm) / Slant;
	if (Room > FarCm - 0.1)
	{
		Part.RoomCm = -1.0;
		return 0.0;
	}
	// How fast the wall itself comes nearer, and not how fast she goes: along a wall that is not the same.
	const double Comes = Part.RoomCm < 0.0 ? 0.0 : FMath::Max(0.0, Part.RoomCm - Room) / Dt;
	Part.RoomCm = Room;
	const double Then = FMath::Max(Room - Comes * GWallSec, FMath::Min(Room, GBodyCm));
	return FMath::Max(0.0, NeedCm - Then);
}

void FMurimHeroGiveWay::Step(const FMurimHeroReach& Last, const FMurimHeroWayOn& Way, const IMurimHeroFloor& Floor,
                             FMurimHeroLeanNow& InOutLean)
{
	if (Way.Dt <= 0.0)
	{
		return;
	}
	Ground = &Floor;
	Dt = Way.Dt;
	OpenAheadCm = Way.OpenAheadCm;
	Rise = Way.Rise;
	Root = Way.RootCm;
	Ahead = MurimHeroMath::YawQuat(Way.FacingYawDeg).GetForwardVector();
	Along = Ahead + FVector(0.0, 0.0, Way.Rise);
	const double FaceOver = OverCm(Face, Last.FaceCm, Last.FaceCm.X + HipsCm.Now + CmFor(TrunkDeg.Now, GFaceLeverCm));
	double KneeOver = 0.0;
	for (int32 Side = 0; Side < 2; ++Side) // Where a wall stands aslant the one further ahead may not come to it first
	{
		const FVector& AtCm = Last.KneeCm[Side];
		const double AheadCm = AtCm.X + HipsCm.Now * GKneePerHips;
		KneeOver = FMath::Max(KneeOver, OverCm(Knees[Side], AtCm, AheadCm));
	}
	HipsCm.Follow(FMath::Clamp(FMath::Max(FaceOver * GHipsShare, KneeOver / GKneePerHips), 0.0, GMostHipsCm),
	              GHipsHalfLifeSec, Dt);
	TrunkDeg.Follow(DegFor(FaceOver - HipsCm.Now, GFaceLeverCm, GMostTrunkDeg), GGivesHalfLifeSec, Dt);
	InOutLean.HipsBackCm = HipsCm.Now;
	InOutLean.ForwardDeg -= TrunkDeg.Now;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector& Hand = Last.HandCm[Side];
		const double HandOver = OverCm(Hands[Side], Hand, Hand.X + CmFor(ArmsDeg[Side].Now, GHandLeverCm));
		ArmsDeg[Side].Follow(DegFor(HandOver, GHandLeverCm, GMostArmDeg), GGivesHalfLifeSec, Dt);
		InOutLean.ArmBackDeg[Side] = ArmsDeg[Side].Now;
	}
}
