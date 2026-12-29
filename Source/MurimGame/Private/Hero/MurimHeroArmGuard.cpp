#include "Hero/MurimHeroArmGuard.h"

namespace
{
// Fitted to the skin of her model, trousers included. The thigh is fuller in front than behind.
constexpr double GThighTopCm = 8.4;
constexpr double GThighEndCm = 5.8;
constexpr double GThighTapersAt = 0.45; // Of the way to the knee
constexpr double GThighAheadCm = 1.0;
constexpr double GPalmCm = 2.0;
constexpr double GKnuckleCm = 1.5;
constexpr double GFingerCm = 1.0;
constexpr double GFingertip = 0.9; // Past the last joint, by the length of the link before it
constexpr double GSoftCm = 2.5;    // The arm begins to open this much before a finger would touch
constexpr double GPassesCm = 2.0;
constexpr double GLeastLeverCm = 20.0;
constexpr double GMostOpenDeg = 14.0;
constexpr double GOpenHalfLifeSec = 0.018;
constexpr double GLookAheadSec = 0.035; // At most this far along the tangent to the wrist arc.
constexpr int32 GLooks = 3;
constexpr double GFoldsDeg = 121.0; // As far as an elbow folds in the clips
constexpr double GFoldsOnDeg = 7.0; // Beyond that it goes ever more slowly, and no further than this

/** Zero well below nothing, the value itself well above, and no corner between. */
double Softened(double Value, double Softness)
{
	return Value <= -Softness ? 0.0 : Value >= Softness ? Value : FMath::Square(Value + Softness) / (4.0 * Softness);
}
} // namespace

void FMurimHeroArmGuard::Init(const FMurimHeroRig& Rig)
{
	Here = Earlier = FPlaces{}; // Those of another skeleton say nothing
	bHasEarlier = false;
	const TCHAR* const Suffix[2] = {TEXT("l"), TEXT("r")};
	const FVector Ahead = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FArm& Arm = Arms[Side];
		Arm = FArm{};
		if (!Rig.IsUsable() || Rig.Chest == INDEX_NONE || Rig.UpperArms[Side] == INDEX_NONE)
		{
			continue;
		}
		ThighFront[Side] = Rig.RefComponent[Rig.Legs[Side].Thigh].InverseTransformVector(Ahead);
		TArray<bool> Hangs;
		TArray<bool> Below;
		Hangs.Init(false, Rig.Num());
		Below.Init(false, Rig.Num());
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			Hangs[Bone] = Bone == Rig.UpperArms[Side] || (Rig.Parents[Bone] != INDEX_NONE && Hangs[Rig.Parents[Bone]]);
			if (Hangs[Bone])
			{
				Arm.Bones.Add(Bone);
			}
			Below[Bone] = Bone == Rig.LowerArms[Side] || (Rig.Parents[Bone] != INDEX_NONE && Below[Rig.Parents[Bone]]);
			if (Below[Bone])
			{
				Arm.Forearm.Add(Bone);
			}
		}
		const auto Add = [&](const FString& Name, double RadiusCm)
		{
			const int32 Bone = Rig.Find(*Name);
			if (Bone != INDEX_NONE)
			{
				Arm.Spots.Add(FSpot{Bone, FVector::ZeroVector, RadiusCm});
			}
			return Bone;
		};
		Add(FString::Printf(TEXT("hand_%s"), Suffix[Side]), GPalmCm);
		for (const TCHAR* const Finger : {TEXT("thumb"), TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")})
		{
			Add(FString::Printf(TEXT("%s_01_%s"), Finger, Suffix[Side]), GKnuckleCm);
			const int32 Last = Add(FString::Printf(TEXT("%s_03_%s"), Finger, Suffix[Side]), GFingerCm);
			if (Last != INDEX_NONE)
			{
				const FTransform& Joint = Rig.RefComponent[Last];
				const FVector Link = Joint.GetLocation() - Rig.RefComponent[Rig.Parents[Last]].GetLocation();
				Arm.Spots.Add(FSpot{Last, Joint.InverseTransformVector(Link * GFingertip), GFingerCm});
			}
		}
	}
}

void FMurimHeroArmGuard::FindPlaces(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, FPlaces& Out) const
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Front = Component[Leg.Thigh].TransformVector(ThighFront[Side]) * GThighAheadCm;
		Out.Thighs[Side] =
		    FThigh{Component[Leg.Thigh].GetLocation() + Front, Component[Leg.Calf].GetLocation() + Front};
		Out.Spots[Side].Reset();
		for (const FSpot& Spot : Arms[Side].Spots)
		{
			Out.Spots[Side].Add(Component[Spot.Bone].TransformPosition(Spot.Offset));
		}
	}
}

double FMurimHeroArmGuard::ShortCm(const FThigh& Thigh, const FVector& AtCm, double RadiusCm, const FVector& Outward)
{
	const FVector Along = Thigh.KneeCm - Thigh.HipCm;
	const double Share =
	    FMath::Clamp(FVector::DotProduct(AtCm - Thigh.HipCm, Along) / FMath::Max(Along.SizeSquared(), 1.0), 0.0, 1.0);
	const FVector Off = AtCm - (Thigh.HipCm + Along * Share);
	const double Aside = FVector::DotProduct(Off, Outward);
	const double Taper = FMath::Max(0.0, (Share - GThighTapersAt) / (1.0 - GThighTapersAt));
	const double Room = FMath::Lerp(GThighTopCm, GThighEndCm, Taper) + RadiusCm;
	const double Over = FMath::Sqrt(FMath::Max(0.0, Off.SizeSquared() - FMath::Square(Aside)));
	const double Short = FMath::Sqrt(FMath::Max(0.0, FMath::Square(Room) - FMath::Square(Over))) - Aside;
	// A hand that goes by in front of the thigh, or over it, has no reason to move aside.
	const double Meets = 1.0 - MurimHeroMath::Ease((Over - Room) / GPassesCm);
	return Short > 0.0 ? Short * Meets : Short;
}

void FMurimHeroArmGuard::LimitElbow(const FMurimHeroRig& Rig, int32 Side, TArray<FTransform>& InOutComponent,
                                    TArray<uint8>& InOutDirty) const
{
	const TArray<int32>& Forearm = Arms[Side].Forearm;
	if (Forearm.IsEmpty() || Arms[Side].Spots.IsEmpty())
	{
		return;
	}
	const FVector Elbow = InOutComponent[Rig.LowerArms[Side]].GetLocation();
	const FVector Upper = (Elbow - InOutComponent[Rig.UpperArms[Side]].GetLocation()).GetSafeNormal();
	const FVector Lower = (InOutComponent[Arms[Side].Spots[0].Bone].GetLocation() - Elbow).GetSafeNormal();
	const double Bend =
	    FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Upper, Lower), -1.0, 1.0)));
	const FVector Hinge = FVector::CrossProduct(Upper, Lower).GetSafeNormal();
	if (Bend <= GFoldsDeg || Hinge.IsZero())
	{
		return;
	}
	const double Folds = GFoldsDeg + GFoldsOnDeg * (1.0 - FMath::Exp((GFoldsDeg - Bend) / GFoldsOnDeg));
	const FQuat Turn(Hinge, FMath::DegreesToRadians(Folds - Bend));
	for (const int32 Bone : Forearm)
	{
		FTransform& Now = InOutComponent[Bone];
		Now.SetLocation(Elbow + Turn.RotateVector(Now.GetLocation() - Elbow));
		Now.SetRotation((Turn * Now.GetRotation()).GetNormalized());
	}
	InOutDirty[Rig.LowerArms[Side]] = 1;
}

double FMurimHeroArmGuard::WantedDeg(const FMurimHeroRig& Rig, const TArray<FTransform>& Component, int32 Side,
                                     const FQuat& Ribs, double Steps) const
{
	const FVector Shoulder = Component[Rig.UpperArms[Side]].GetLocation();
	const FVector Outward = Ribs.GetRightVector() * (Side == 0 ? -1.0 : 1.0);
	const auto GoesTo = [Steps](const FVector& Is, const FVector& Was) { return Is + (Is - Was) * Steps; };
	double Most = 0.0;
	for (int32 Index = 0; Index < Arms[Side].Spots.Num(); ++Index)
	{
		const FVector At = GoesTo(Here.Spots[Side][Index], Earlier.Spots[Side][Index]);
		double Short = -UE_DOUBLE_BIG_NUMBER;
		for (int32 Leg = 0; Leg < 2; ++Leg) // An arm that swings across her meets the other one
		{
			const FThigh Thigh{GoesTo(Here.Thighs[Leg].HipCm, Earlier.Thighs[Leg].HipCm),
			                   GoesTo(Here.Thighs[Leg].KneeCm, Earlier.Thighs[Leg].KneeCm)};
			Short = FMath::Max(Short, ShortCm(Thigh, At, Arms[Side].Spots[Index].RadiusCm, Outward));
		}
		const double Lever = FMath::Max(GLeastLeverCm, FVector::DotProduct(Shoulder - At, Ribs.GetUpVector()));
		Most = FMath::Max(Most, FMath::RadiansToDegrees(FMath::Atan2(Softened(Short, GSoftCm), Lever)));
	}
	return FMath::Min(Most, GMostOpenDeg);
}

void FMurimHeroArmGuard::Step(const FMurimHeroRig& Rig, double Dt, TArray<FTransform>& InOutComponent,
                              TArray<uint8>& InOutDirty)
{
	if (!Rig.IsUsable())
	{
		return;
	}
	LimitElbow(Rig, 0, InOutComponent, InOutDirty);
	LimitElbow(Rig, 1, InOutComponent, InOutDirty);
	Swap(Earlier, Here);
	FindPlaces(Rig, InOutComponent, Here);
	const bool bGoesOn = Dt > 0.0 && bHasEarlier;
	if (!bGoesOn)
	{
		Earlier = Here; // Nothing to go on by, as after a teleport
	}
	bHasEarlier = Dt > 0.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FArm& Arm = Arms[Side];
		if (Arm.Spots.IsEmpty())
		{
			continue;
		}
		const FQuat Ribs = InOutComponent[Rig.Chest].GetRotation() *
		                   Rig.RefComponent[Rig.Chest].GetRotation().Inverse() *
		                   MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		const double Present = WantedDeg(Rig, InOutComponent, Side, Ribs, 0.0);
		double Wanted = Present;
		for (int32 Look = 1; bGoesOn && Look <= GLooks; ++Look)
		{
			const double Steps = GLookAheadSec * Look / (GLooks * Dt);
			// A hand following an arc quickly leaves its tangent. Rely on the
			// measured clearance most, especially as the swing turns round.
			const double Confidence = 1.0 / (1.0 + FMath::Square(Steps * Dt / GOpenHalfLifeSec));
			Wanted = FMath::Max(Wanted, Confidence * WantedDeg(Rig, InOutComponent, Side, Ribs, Steps));
		}
		double Off = Dt > 0.0 ? Arm.OpenDeg - Wanted : 0.0;
		Arm.OpenSpeed = Dt > 0.0 ? Arm.OpenSpeed : 0.0;
		MurimHeroMath::DecaySpring(Off, Arm.OpenSpeed, GOpenHalfLifeSec, Dt);
		// Do not let the spring's delay carry a hand into the advancing thigh.
		// Take part of the measured correction immediately, then let the
		// spring carry the rest. A hard stop here would kick the shoulder.
		Arm.OpenDeg = FMath::Max(Wanted + Off, Present * 0.94);
		if (Wanted == 0.0 && FMath::Abs(Arm.OpenDeg) < 1.0e-2 && FMath::Abs(Arm.OpenSpeed) < 1.0)
		{
			Arm.OpenDeg = Arm.OpenSpeed = 0.0;
			continue;
		}
		const FQuat Turn(Ribs.GetForwardVector(), FMath::DegreesToRadians(Side == 0 ? -Arm.OpenDeg : Arm.OpenDeg));
		const FVector Shoulder = InOutComponent[Rig.UpperArms[Side]].GetLocation();
		for (const int32 Bone : Arm.Bones)
		{
			FTransform& Now = InOutComponent[Bone];
			Now.SetLocation(Shoulder + Turn.RotateVector(Now.GetLocation() - Shoulder));
			Now.SetRotation((Turn * Now.GetRotation()).GetNormalized());
		}
		InOutDirty[Rig.UpperArms[Side]] = 1; // The rest of the arm keeps its place on it
	}
}
