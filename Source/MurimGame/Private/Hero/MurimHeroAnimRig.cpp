#include "Hero/MurimHeroAnimRig.h"

namespace
{
constexpr double HalfLn2 = 0.69314718055994531;
}

namespace MurimHeroMath
{
void DecaySpring(double& InOutValue, double& InOutVelocity, double HalfLifeSec, double Dt)
{
	const double Rate = 2.0 * HalfLn2 / FMath::Max(HalfLifeSec, 1.0e-4);
	const double Lead = InOutVelocity + InOutValue * Rate;
	const double Fade = FMath::Exp(-Rate * Dt);
	InOutValue = Fade * (InOutValue + Lead * Dt);
	InOutVelocity = Fade * (InOutVelocity - Lead * Rate * Dt);
}

void DecaySpring(FVector& InOutValue, FVector& InOutVelocity, double HalfLifeSec, double Dt)
{
	for (int32 Axis = 0; Axis < 3; ++Axis)
	{
		DecaySpring(InOutValue[Axis], InOutVelocity[Axis], HalfLifeSec, Dt);
	}
}

FQuat YawQuat(double YawDeg)
{
	return FQuat(FVector::UpVector, FMath::DegreesToRadians(YawDeg));
}

double YawOf(const FVector& Direction)
{
	return FMath::RadiansToDegrees(FMath::Atan2(Direction.Y, Direction.X));
}

double Ease(double Alpha)
{
	const double A = FMath::Clamp(Alpha, 0.0, 1.0);
	return A * A * (3.0 - 2.0 * A);
}

double StepShare(double Previous, double Now)
{
	const double Left = 1.0 - Previous;
	return Left <= 1.0e-6 ? 1.0 : FMath::Clamp((Now - Previous) / Left, 0.0, 1.0);
}
} // namespace MurimHeroMath

namespace
{
/**
 * Yaw, then roll, then pitch about the side of the foot. A heel kicked up past the vertical in a run keeps its yaw,
 * where the engine's rotator would turn the foot round.
 */
FQuat LeanOf(const FMurimHeroPrint& Print)
{
	return FRotator(0.0, Print.YawDeg, 0.0).Quaternion() * FRotator(0.0, 0.0, Print.RollDeg).Quaternion() *
	       FRotator(Print.PitchDeg, 0.0, 0.0).Quaternion();
}

void ReadLean(const FQuat& Lean, FMurimHeroPrint& OutPrint)
{
	const FVector Side = Lean.RotateVector(FVector::RightVector);
	OutPrint.YawDeg = FMath::RadiansToDegrees(FMath::Atan2(-Side.X, Side.Y));
	OutPrint.RollDeg = -FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(Side.Z, -1.0, 1.0)));
	const FQuat Level =
	    FRotator(0.0, OutPrint.YawDeg, 0.0).Quaternion() * FRotator(0.0, 0.0, OutPrint.RollDeg).Quaternion();
	const FVector Toes = Level.UnrotateVector(Lean.RotateVector(FVector::ForwardVector));
	OutPrint.PitchDeg = FMath::RadiansToDegrees(FMath::Atan2(Toes.Z, Toes.X));
	// A sprint brings the heel right round to the seat. Toes never point up past a right angle.
	OutPrint.PitchDeg -= OutPrint.PitchDeg > 100.0 ? 360.0 : 0.0;
}
} // namespace

FMurimHeroPrint FMurimHeroLeg::PrintOf(const FTransform& FootBone, const FVector& Normal) const
{
	const FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector, Normal);
	const FQuat Lean = Tilt.Inverse() * FootBone.GetRotation() * FlatFromFoot.Inverse();
	FMurimHeroPrint Print;
	ReadLean(Lean, Print);
	if (Print.PitchDeg <= 0.0)
	{
		Print.BallCm = FootBone.GetLocation() + Tilt.RotateVector(Lean.RotateVector(BallFromAnkle));
		return Print;
	}
	const FVector HeelCm = FootBone.GetLocation() + Tilt.RotateVector(Lean.RotateVector(HeelFromAnkle));
	Print.BallCm =
	    HeelCm + Tilt.RotateVector(MurimHeroMath::YawQuat(Print.YawDeg).RotateVector(BallFromAnkle - HeelFromAnkle));
	return Print;
}

FTransform FMurimHeroLeg::FootOf(const FMurimHeroPrint& Print, const FVector& Normal) const
{
	const FQuat Tilt = FQuat::FindBetweenNormals(FVector::UpVector, Normal);
	const FQuat Lean = LeanOf(Print);
	FVector AnkleCm = Print.BallCm - Tilt.RotateVector(Lean.RotateVector(BallFromAnkle));
	if (Print.PitchDeg > 0.0)
	{
		const FVector Along = MurimHeroMath::YawQuat(Print.YawDeg).RotateVector(BallFromAnkle - HeelFromAnkle);
		AnkleCm = Print.BallCm - Tilt.RotateVector(Along) - Tilt.RotateVector(Lean.RotateVector(HeelFromAnkle));
	}
	return FTransform((Tilt * Lean * FlatFromFoot).GetNormalized(), AnkleCm);
}

double FMurimHeroLeg::ToePitchDeg(const FQuat& BallBone, const FVector& Normal) const
{
	FMurimHeroPrint Toes;
	ReadLean(FQuat::FindBetweenNormals(FVector::UpVector, Normal).Inverse() * BallBone * FlatFromBall.Inverse(), Toes);
	return Toes.PitchDeg;
}

FQuat FMurimHeroRig::TurnOf(int32 Bone, const TArray<FTransform>& Local) const
{
	FQuat Turn = FQuat::Identity;
	for (int32 At = Bone; At != INDEX_NONE; At = Parents[At])
	{
		Turn = Local[At].GetRotation() * Turn;
	}
	return Turn;
}

void FMurimHeroRig::ToComponent(const TArray<FTransform>& Local, TArray<FTransform>& OutComponent) const
{
	OutComponent.SetNum(Num(), EAllowShrinking::No);
	for (int32 Bone = 0; Bone < Num(); ++Bone)
	{
		OutComponent[Bone] = Parents[Bone] == INDEX_NONE ? Local[Bone] : Local[Bone] * OutComponent[Parents[Bone]];
	}
}

bool FMurimHeroRig::BuildLeg(int32 Side, const TCHAR* Suffix)
{
	FMurimHeroLeg& Leg = Legs[Side];
	Leg.Thigh = Find(*FString::Printf(TEXT("thigh_%s"), Suffix));
	Leg.Calf = Find(*FString::Printf(TEXT("calf_%s"), Suffix));
	Leg.Foot = Find(*FString::Printf(TEXT("foot_%s"), Suffix));
	Leg.Ball = Find(*FString::Printf(TEXT("ball_%s"), Suffix));
	if (Leg.Thigh == INDEX_NONE || Leg.Calf == INDEX_NONE || Leg.Foot == INDEX_NONE || Leg.Ball == INDEX_NONE)
	{
		return false;
	}
	const FVector Hip = RefComponent[Leg.Thigh].GetLocation();
	const FVector Knee = RefComponent[Leg.Calf].GetLocation();
	const FVector Ankle = RefComponent[Leg.Foot].GetLocation();
	const FVector Ball = RefComponent[Leg.Ball].GetLocation();
	Leg.ThighCm = FVector::Dist(Hip, Knee);
	Leg.CalfCm = FVector::Dist(Knee, Ankle);
	Leg.FlatFromFoot =
	    MurimHeroMath::YawQuat(-MurimHeroMath::YawOf(Ball - Ankle)) * RefComponent[Leg.Foot].GetRotation();
	Leg.FlatFromBall =
	    MurimHeroMath::YawQuat(-MurimHeroMath::YawOf(Ball - Ankle)) * RefComponent[Leg.Ball].GetRotation();
	Leg.BallFromAnkle = FVector((Ball - Ankle).Size2D(), 0.0, -Ankle.Z);
	Leg.HeelFromAnkle = FVector(-HeelBehindCm, 0.0, -Ankle.Z);
	return Leg.ThighCm > 1.0 && Leg.CalfCm > 1.0;
}

bool FMurimHeroRig::Build(const TArray<FName>& InNames, const TArray<int32>& InParents,
                          const TArray<FTransform>& InRefLocal)
{
	Names = InNames;
	Parents = InParents;
	RefLocal = InRefLocal;
	ToComponent(RefLocal, RefComponent);
	Pelvis = Find(TEXT("pelvis"));
	Head = Find(TEXT("head"));
	Neck = Find(TEXT("neck_01"));
	UpperArms[0] = Find(TEXT("upperarm_l"));
	UpperArms[1] = Find(TEXT("upperarm_r"));
	LowerArms[0] = Find(TEXT("lowerarm_l"));
	LowerArms[1] = Find(TEXT("lowerarm_r"));
	Hands[0] = Find(TEXT("hand_l"));
	Hands[1] = Find(TEXT("hand_r"));
	Fingers[0] = Find(TEXT("middle_03_l"));
	Fingers[1] = Find(TEXT("middle_03_r"));
	bUsable = BuildLeg(0, TEXT("l")) && BuildLeg(1, TEXT("r")) && Pelvis != INDEX_NONE && Head != INDEX_NONE;
	Lead.Reset();
	for (const TCHAR* Name : {TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03"), TEXT("spine_04"), TEXT("spine_05"),
	                          TEXT("neck_01"), TEXT("neck_02")})
	{
		if (const int32 Bone = Find(Name); Bone != INDEX_NONE)
		{
			Lead.Add(Bone);
		}
	}
	ShareLean();
	MarkRegions();
	if (bUsable)
	{
		FindHinges();
	}
	return bUsable;
}

/** Which bones hang from the pelvis, ride over the hips or belong to an arm. */
void FMurimHeroRig::MarkRegions()
{
	UnderPelvis.Init(false, Num());
	OverHips.Init(false, Num());
	InArms.Init(false, Num());
	const int32 Collars[] = {Find(TEXT("clavicle_l")), Find(TEXT("clavicle_r"))};
	for (int32 Bone = 0; Bone < Num(); ++Bone)
	{
		InArms[Bone] =
		    Bone == Collars[0] || Bone == Collars[1] || (Parents[Bone] != INDEX_NONE && InArms[Parents[Bone]]);
		UnderPelvis[Bone] = Bone == Pelvis || (Parents[Bone] != INDEX_NONE && UnderPelvis[Parents[Bone]]);
		OverHips[Bone] =
		    (!Lead.IsEmpty() && Bone == Lead[0]) || (Parents[Bone] != INDEX_NONE && OverHips[Parents[Bone]]);
	}
}

void FMurimHeroRig::FindHinges()
{
	// The two feet can toe out, so the way she faces comes from the line across the hips.
	const FVector Across = RefComponent[Legs[1].Thigh].GetLocation() - RefComponent[Legs[0].Thigh].GetLocation();
	ForwardYawDeg = MurimHeroMath::YawOf(FVector(Across.Y, -Across.X, 0.0));
	ForwardYawDeg = FMath::GridSnap(ForwardYawDeg, 90.0);
	const FVector Right = MurimHeroMath::YawQuat(ForwardYawDeg).GetRightVector();
	for (FMurimHeroLeg& Leg : Legs)
	{
		Leg.ThighHinge = RefComponent[Leg.Thigh].GetRotation().UnrotateVector(Right);
		Leg.CalfHinge = RefComponent[Leg.Calf].GetRotation().UnrotateVector(Right);
		FindFollowers(Leg);
	}
}

/** More from bone to bone up the spine, and back to none over the neck, so that her head stays level. */
void FMurimHeroRig::ShareLean()
{
	const int32 AtNeck = Lead.IndexOfByKey(Neck);
	const int32 Spine = AtNeck == INDEX_NONE ? Lead.Num() : AtNeck;
	LeadLeanShare.Reset();
	for (int32 Index = 0; Index < Lead.Num(); ++Index)
	{
		LeadLeanShare.Add(Index < Spine ? FMath::Lerp(HipsLeanShare, 1.0, (Index + 1.0) / Spine)
		                                : 1.0 - (Index - Spine + 1.0) / (Lead.Num() - Spine + 1.0));
	}
	Chest = Spine > 0 ? Lead[Spine - 1] : INDEX_NONE;
}

void FMurimHeroRig::FindFollowers(FMurimHeroLeg& Leg) const
{
	Leg.Followers.Reset();
	const int32 Solved[] = {Leg.Thigh, Leg.Calf, Leg.Foot};
	for (int32 Bone = Leg.Thigh + 1; Bone < Num(); ++Bone)
	{
		const bool bSolved = MakeArrayView(Solved).Contains(Bone);
		if (!bSolved && (MakeArrayView(Solved).Contains(Parents[Bone]) || Leg.Followers.Contains(Parents[Bone])))
		{
			Leg.Followers.Add(Bone);
		}
	}
}
