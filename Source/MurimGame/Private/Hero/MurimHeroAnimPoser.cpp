#include "Hero/MurimHeroAnimPoser.h"

namespace
{
constexpr double GMaxCarrySpeed = 16.0; // Radians a second an old pose may pass on
constexpr double GMaxPelvisDropCm = 26.0;
constexpr double GLevelPelvisDropCm = 11.0;
constexpr double GMaxPelvisRiseCm = 14.0;
constexpr double GFreeShiftCm = 2.0; // Standing, the hips may be this far from over the feet
constexpr double GFullShiftCm = 5.0; // From here they go all the way
constexpr double GMostShiftCm = 16.0;
constexpr double GShiftHalfLifeSec = 0.08;
constexpr double GHeelDegPerSec = 900.0;
constexpr double GComesBackDegPerSec = 1200.0;
constexpr double GHalfLifePerRad = 0.030; // A pose far from the new one takes longer to leave, so no joint is flung
constexpr double GHangingToeCm = 9.5;     // From the ball joint to the outside of the sandal as it turns over
constexpr double GAnkleUnderHipCm = 16.0;
constexpr double GMostToeBendDeg = 62.0;
constexpr double GFlatEnoughDeg = -15.0;
constexpr double GHeelOverStepSec = 0.08;
constexpr double GStepBelowCm = 8.0;         // Half a riser, before the body itself has reached the stair
constexpr double GFinishReachingSec = 0.025; // Give the landing its last fraction of a step
constexpr double GWalkExtendDegPerSec = 720.0;
constexpr double GJogExtendDegPerSec = 1200.0;
constexpr double GSprintExtendDegPerSec = 1800.0;
constexpr double GStretchedClearCm = 2.6;
constexpr double GHeelStepCm = 2.5; // Ground this far over the plane the foot lands on is a step, not paving
constexpr double GFallFadePerSec = 7.0;
constexpr double GSoftenPerSec = 9.0;
constexpr double GPelvisAheadSec = 0.12;
constexpr double GLandAheadSec = 0.04;
constexpr double GHeelAheadSec = 0.05;
constexpr double GPushOffPitchDeg = -52.0; // The heel on the last frame of a long stride
constexpr double GMostAheadDropCm = 14.0;
constexpr double GSoonHalfLifeSec = 0.06;
constexpr double GGoesDownCm = 1.0; // Under the lowest of their own way they may go this far down for a foot
constexpr double GWalkLeadsMore = 0.35;
constexpr double GLooksAhead = 0.3; // Of the lead, by the head alone
constexpr double GMostLagCm = 14.0;
constexpr double GJogFootTurnDeg = 30.0; // A foot that still points along the approach
constexpr double GJogLagCm = 2.0;        // A small shift over the foot still pushing off on the outside of the turn
constexpr double GLagHalfLifeSec = 0.012;
constexpr double GJogReturnSec = 0.03; // Centre the hips again before the other foot comes down
constexpr double GShortByCm = 0.3;
constexpr double GHeelBackDegPerSec = 250.0;
constexpr double GWalksCmPerSec = 220.0;
constexpr double GWalksOverCm = 3.0;       // The same at a walk, whose legs are straighter
constexpr double GOnePlaneCm = 1.5;        // Feet this far off one plane stand on paving, twice as far on two levels
constexpr double GLeastSlopeTilt = 0.0002; // One degree
constexpr double GSlopeTilt = 0.0024;      // Four degrees
constexpr double GLevelTilt = 0.0387;      // 16 degrees, as what is missing of an upright normal
constexpr double GPassingReach = 0.22;     // Of the leg, between the hips and an ankle in the air

bool Jogs(const FMurimHeroPoseInput& Input)
{
	return Input.Score.SampleCount > 0 && Input.Score.Samples[0].Clip == EMurimHeroClip::Jog;
}

/** The torso leads into a corner. The outside foot can still point down the old path as she comes out. */
bool JoggingTurn(const FMurimHeroPoseInput& Input)
{
	if (!Jogs(Input) || Input.Score.bOnTreads)
	{
		return false;
	}
	for (const FMurimHeroFootGoal& Foot : Input.Goals)
	{
		if (Foot.bPlanted &&
		    FMath::Abs(FRotator::NormalizeAxis(Foot.Print.YawDeg - Input.FacingYawDeg)) > GJogFootTurnDeg)
		{
			return true;
		}
	}
	return FMath::Abs(Input.TorsoLeadDeg) > 1.0;
}

FVector TurnBetween(const FQuat& From, const FQuat& To)
{
	FQuat Delta = To * From.Inverse();
	Delta.EnforceShortestArcWith(FQuat::Identity);
	return Delta.ToRotationVector();
}

bool Finite(const FTransform& Transform)
{
	return !Transform.ContainsNaN();
}

/** In a sprint both legs carry the hips through flight. As she brakes, only a foot already down can pull on them. */
bool CarriesThroughFlight(const FMurimHeroScore& Score)
{
	const EMurimHeroClip Clip = Score.SampleCount > 0 ? Score.Samples[0].Clip : EMurimHeroClip::Count;
	return Score.bSprints && Clip != EMurimHeroClip::SprintStopL && Clip != EMurimHeroClip::SprintStopR;
}
} // namespace

void FMurimHeroPoser::Init(const FMurimHeroRig& InRig)
{
	Rig = InRig;
	Target = Rig.RefLocal;
	Scratch = Rig.RefLocal;
	Earlier = Rig.RefLocal;
	Posed = Rig.RefLocal;
	LastPosed = Rig.RefLocal;
	OlderPosed = Rig.RefLocal;
	FinalLocal = Rig.RefLocal;
	Component = Rig.RefComponent;
	Carries.Init(FCarry{}, Rig.Num());
	PosesSeen = 0;
	PelvisCm = PelvisSpeed = 0.0;
	ShiftCm = ShiftSpeed = FVector::ZeroVector;
	HeelLean[0] = HeelLean[1] = 0.0;
	LastReachSq[0] = LastReachSq[1] = 0.0;
	LeadDeg = LeadSpeed = 0.0;
	FallNow = FallSec = 0.0;
	Result = FMurimHeroPoseResult{};
	Hair.Init(Rig);
	BaseDirtyBones.Init(0, Rig.Num());
	Hair.MarkBones(Rig, BaseDirtyBones);
	if (Rig.Head != INDEX_NONE)
	{
		BaseDirtyBones[Rig.Head] = 1;
	}
	DirtyBones = BaseDirtyBones;
}

void FMurimHeroPoser::Mix(const FMurimHeroClipSet& Clips, const FMurimHeroScore& Score, bool bEarlier, FSampler Sampler,
                          TArray<FTransform>& Out)
{
	double Total = 0.0;
	double UpperTotal = 0.0;
	bool bFirst = true;
	bool bMixed = false;
	FQuat Trunk = FQuat::Identity;
	for (int32 Index = 0; Index < Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Score.Samples[Index];
		if (Sample.Clip == EMurimHeroClip::Count || !Clips.Has(Sample.Clip))
		{
			continue;
		}
		const double Time01 = bEarlier ? Sample.EarlierTime01 : Sample.Time01;
		TArray<FTransform>& To = bFirst ? Out : Scratch;
		if (To.Num() != Rig.Num())
		{
			To = Rig.RefLocal;
		}
		Sampler(Sample.Clip, Time01, To);
		if (const double Turned = Clips.FeetOf(Sample.Clip).TurnAt(Time01); Turned != 0.0 && Rig.Num() > 0)
		{
			// The movement model turns her, not the clip. The turn comes off the hips themselves: kept in the root, the
			// two halves of a pivot would fade out one by one and spin her round when the clip hands over.
			TakeOffTurn(Turned, To);
		}
		Total += Sample.Weight;
		UpperTotal += Sample.UpperWeight;
		if (bFirst)
		{
			bFirst = false;
			Trunk = Rig.TurnOf(Rig.TrunkFoot(), Out);
			continue;
		}
		const float Share = static_cast<float>(Sample.Weight / FMath::Max(Total, UE_SMALL_NUMBER));
		const float UpperShare = static_cast<float>(Sample.UpperWeight / FMath::Max(UpperTotal, UE_SMALL_NUMBER));
		Trunk = FQuat::Slerp(Trunk, Rig.TurnOf(Rig.TrunkFoot(), Scratch), UpperShare);
		bMixed = true;
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			Out[Bone].BlendWith(Scratch[Bone], Rig.OverHips[Bone] ? UpperShare : Share);
		}
	}
	// The hips go over with the legs. What stands on them must not tip along with them.
	if (const int32 Bone = Rig.TrunkFoot(); bMixed && Bone != INDEX_NONE)
	{
		Out[Bone].SetRotation((Rig.TurnOf(Rig.Parents[Bone], Out).Inverse() * Trunk).GetNormalized());
	}
	if (bFirst)
	{
		Out = Rig.RefLocal;
	}
}

void FMurimHeroPoser::TakeOffTurn(double TurnedDeg, TArray<FTransform>& InOutLocal) const
{
	const FTransform Back = InOutLocal[0] * FTransform(MurimHeroMath::YawQuat(-TurnedDeg)) * InOutLocal[0].Inverse();
	for (int32 Bone = 1; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.Parents[Bone] == 0)
		{
			InOutLocal[Bone] *= Back;
		}
	}
}

void FMurimHeroPoser::BeginCarry(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler)
{
	Mix(Clips, Input.Score, true, Sampler, Earlier);
	const bool bMoving = PosesSeen > 1;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		FCarry& Carry = Carries[Bone];
		Carry.Turn = TurnBetween(Earlier[Bone].GetRotation(), LastPosed[Bone].GetRotation());
		Carry.Move = LastPosed[Bone].GetLocation() - Earlier[Bone].GetLocation();
		Carry.TurnSpeed = Carry.MoveSpeed = FVector::ZeroVector;
		Carry.HalfLifeSec = FMath::Max(Input.Score.BlendHalfLifeSec, Carry.Turn.Size() * GHalfLifePerRad);
		if (bMoving)
		{
			const FVector Was = TurnBetween(OlderPosed[Bone].GetRotation(), LastPosed[Bone].GetRotation()) / LastDt;
			const FVector Will = TurnBetween(Earlier[Bone].GetRotation(), Target[Bone].GetRotation()) / Input.Dt;
			Carry.TurnSpeed = (Was - Will).GetClampedToMaxSize(GMaxCarrySpeed);
			Carry.MoveSpeed = ((LastPosed[Bone].GetLocation() - OlderPosed[Bone].GetLocation()) / LastDt -
			                   (Target[Bone].GetLocation() - Earlier[Bone].GetLocation()) / Input.Dt)
			                      .GetClampedToMaxSize(300.0);
		}
	}
}

void FMurimHeroPoser::ApplyCarry(double Dt)
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		FCarry& Carry = Carries[Bone];
		MurimHeroMath::DecaySpring(Carry.Turn, Carry.TurnSpeed, Carry.HalfLifeSec, Dt);
		MurimHeroMath::DecaySpring(Carry.Move, Carry.MoveSpeed, Carry.HalfLifeSec, Dt);
		Posed[Bone] = Target[Bone];
		Posed[Bone].SetRotation(
		    (FQuat::MakeFromRotationVector(Carry.Turn) * Target[Bone].GetRotation()).GetNormalized());
		Posed[Bone].SetLocation(Target[Bone].GetLocation() + Carry.Move);
	}
}

void FMurimHeroPoser::LevelHead(FTransform& Head, double YawDeg, double SpeedCmPerSec) const
{
	// Lean of the head away from upright, without its yaw.
	const FQuat Upright = MurimHeroMath::YawQuat(YawDeg - Rig.ForwardYawDeg) * Rig.RefComponent[Rig.Head].GetRotation();
	const FVector Up = (Head.GetRotation() * Upright.Inverse()).RotateVector(FVector::UpVector);
	const FQuat Back = FQuat::FindBetweenNormals(Up, FVector::UpVector);
	const double Share = FMath::GetMappedRangeValueClamped(FVector2D(0.0, 380.0), FVector2D(0.35, 0.75), SpeedCmPerSec);
	FVector Turn = Back.ToRotationVector() * Share;
	Turn = Turn.GetClampedToMaxSize(FMath::DegreesToRadians(24.0));
	Head.SetRotation((FQuat::MakeFromRotationVector(Turn) * Head.GetRotation()).GetNormalized());
}

FQuat FMurimHeroPoser::FallTurn(int32 Bone, double FacingDeg) const
{
	double Swing = 0.0; // Forward about the way across her body
	double Open = 0.0;  // Away from her side
	double Outward = 1.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		// Each limb has its own slow rhythm, so left and right never fall into step.
		const double Beat = 2.0 * UE_DOUBLE_PI * FallSec * (Side == 0 ? 0.83 : 0.71) + Side * 2.3;
		if (Bone == Rig.UpperArms[Side])
		{
			Swing = 13.0 * FMath::Sin(Beat);
			Open = 9.0 + 8.0 * FMath::Sin(Beat * 0.77 + 0.9);
			Outward = Side == 0 ? -1.0 : 1.0;
		}
		else if (Bone == Rig.Legs[Side].Thigh)
		{
			Swing = 11.0 * FMath::Sin(Beat * 0.9 + 1.4);
		}
		else if (Bone == Rig.Legs[Side].Calf)
		{
			Swing = -9.0 * (1.0 + FMath::Sin(Beat * 0.9 + 0.5));
		}
	}
	if (!Rig.Lead.IsEmpty() && Bone == Rig.Lead[0])
	{
		Swing = 4.0 * FMath::Sin(2.0 * UE_DOUBLE_PI * FallSec * 0.47);
	}
	if (Swing == 0.0 && Open == 0.0)
	{
		return FQuat::Identity;
	}
	const FQuat Face = MurimHeroMath::YawQuat(FacingDeg);
	return FQuat(Face.GetRightVector(), -FMath::DegreesToRadians(Swing * FallNow)) *
	       FQuat(Face.GetForwardVector(), FMath::DegreesToRadians(Open * Outward * FallNow));
}

void FMurimHeroPoser::Compose(const FMurimHeroPoseInput& Input)
{
	// The component may face another way than the movement model says. The root makes up the difference.
	const double ComponentYaw = MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	const double Facing = Input.FacingYawDeg - ComponentYaw;
	Posed[0] *= FTransform(MurimHeroMath::YawQuat(FRotator::NormalizeAxis(Facing - Rig.ForwardYawDeg)));
	// She turns slower at a walk, so the model's lead is smaller there. Head and shoulders still go first.
	const double Walks = !Input.Score.bWalks
	                         ? 0.0
	                         : FMath::GetMappedRangeValueClamped(FVector2D(GWalksCmPerSec, GWalksCmPerSec + 60.0),
	                                                             FVector2D(1.0, 0.0), Input.SpeedCmPerSec);
	const double WantLead = Input.TorsoLeadDeg * Input.Score.LeadShare * (1.0 + GWalkLeadsMore * Walks);
	double Off = Input.bSnap ? 0.0 : LeadDeg - WantLead;
	MurimHeroMath::DecaySpring(Off, LeadSpeed, 0.03, Input.Dt);
	LeadDeg = WantLead + Off;
	const double WantLook = LeadDeg * GLooksAhead * Walks;
	Off = Input.bSnap ? 0.0 : LookDeg - WantLook;
	MurimHeroMath::DecaySpring(Off, LookSpeed, 0.02, Input.Dt);
	LookDeg = WantLook + Off;
	const double SpineStep = Rig.Lead.IsEmpty() ? 0.0 : LeadDeg / Rig.Lead.Num();
	FallNow += FMath::Clamp(Input.Score.FallLife - FallNow, -Input.Dt * GFallFadePerSec, Input.Dt * GFallFadePerSec);
	FallSec = Input.Score.FallLife > 0.0 ? Input.Score.FallSec : FallSec + Input.Dt;
	int32 Next = 0;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		Component[Bone] = Parent == INDEX_NONE ? Posed[Bone] : Posed[Bone] * Component[Parent];
		if (FallNow > 0.0)
		{
			const FQuat Turn = FallTurn(Bone, Facing);
			if (!Turn.IsIdentity(0.0))
			{
				Component[Bone].SetRotation((Turn * Component[Bone].GetRotation()).GetNormalized());
				DirtyBones[Bone] = 1;
			}
		}
		if (Next < Rig.Lead.Num() && Bone == Rig.Lead[Next])
		{
			++Next;
			if (SpineStep != 0.0)
			{
				Component[Bone].SetRotation(
				    (MurimHeroMath::YawQuat(SpineStep) * Component[Bone].GetRotation()).GetNormalized());
				DirtyBones[Bone] = 1;
			}
		}
		if (Bone == Rig.Head)
		{
			Component[Bone].SetRotation(
			    (MurimHeroMath::YawQuat(LookDeg) * Component[Bone].GetRotation()).GetNormalized());
			LevelHead(Component[Bone], Facing + LeadDeg + LookDeg, Input.SpeedCmPerSec);
		}
	}
}

double FMurimHeroPoser::PelvisAheadCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                      const FVector (&Normals)[2], double NowCm) const
{
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	double Lowest = NowCm - GMostAheadDropCm;
	double Ahead = NowCm;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Then = Wanted[Side];
		double Sinks = 0.0;
		if (Goal.bPlanted)
		{
			Sinks = ForHips[Side].HipsCm;
			Then.PitchDeg += ForHips[Side].HeelDeg;
			// As she rounds a corner the straight-line prediction is only good as far as the heel rise.
			const double AheadSec = JoggingTurn(Input) ? GHeelAheadSec : GPelvisAheadSec;
			Then.BallCm -= Moves * FMath::Min(Goal.StaySec, AheadSec);
		}
		else // The hips do not come down on a knee that is passing under them
		{
			const double Now = Leg.FootOf(Then, Normals[Side]).GetLocation().Z;
			Lowest = FMath::Max(Lowest, Now + Leg.LengthCm() * GPassingReach - Hip.Z);
			if (Goal.LandSec < 0.0 || Goal.LandSec > GLandAheadSec)
			{
				continue;
			}
			// They do go down with a foot that is about to land on a lower step.
			Then.BallCm = Input.ComponentToWorld.InverseTransformPosition(Goal.LandCm) - Moves * Goal.LandSec;
		}
		if (FVector::DotProduct(Then.BallCm - Hip, Moves) < 0.0)
		{
			Then.PitchDeg = FMath::Min(Then.PitchDeg, GPushOffPitchDeg);
		}
		const FVector Ankle = Leg.FootOf(Then, Normals[Side]).GetLocation();
		const double Reach = FMath::Max(ReachCm(Side), ReachCm(Side, ForHips[Side].ReachCm));
		const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - FVector::DistSquared2D(Hip, Ankle)));
		Ahead = FMath::Min(Ahead, Ankle.Z + Tall - Hip.Z - Sinks);
	}
	return FMath::Max(Ahead, Lowest);
}

/** In a sharp turn the body leaves a foot that still stands. The hips lag behind a little before they go down for it.
 */
FVector FMurimHeroPoser::LagCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const
{
	FVector Lag = FVector::ZeroVector;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (!Input.Goals[Side].bPlanted)
		{
			continue;
		}
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Print = Wanted[Side];
		const double Reach = ReachCm(Side);
		const double Down = FMath::Max(0.0, Component[Rig.Pelvis].GetLocation().Z - LowHipsCm) + GGoesDownCm;
		FMurimHeroLegSolve::LeanBesideHer(Leg, Hip - FVector(0.0, 0.0, Down), FVector::UpVector, Reach, Print);
		const FVector Ankle = Leg.FootOf(Print, FVector::UpVector).GetLocation();
		const FVector Off(Ankle.X - Hip.X, Ankle.Y - Hip.Y, 0.0);
		const double Tall = Hip.Z - Down - Ankle.Z;
		const double Near = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Tall * Tall));
		Lag += Off.GetSafeNormal() * FMath::Max(0.0, Off.Size() - Near);
	}
	return Lag.GetClampedToMaxSize(JoggingTurn(Input) ? GJogLagCm : GMostLagCm);
}

FVector FMurimHeroPoser::WantedShiftCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const
{
	if (!Input.Score.bStanding)
	{
		return Turns(Input) || JoggingTurn(Input) ? LagCm(Input, Wanted) * OnLevel(Input) : FVector::ZeroVector;
	}
	FVector Off = FVector::ZeroVector;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		Off += 0.5 * (Wanted[Side].BallCm - Leg.PrintOf(Component[Leg.Foot], FVector::UpVector).BallCm);
	}
	Off.Z = 0.0;
	const double Share = MurimHeroMath::Ease((Off.Size() - GFreeShiftCm) / (GFullShiftCm - GFreeShiftCm));
	return (Off * Share).GetClampedToMaxSize(GMostShiftCm);
}

void FMurimHeroPoser::TranslatePelvis(const FVector& Offset)
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.UnderPelvis[Bone])
		{
			Component[Bone].AddToTranslation(Offset);
		}
	}
}

void FMurimHeroPoser::ShiftHips(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2])
{
	const FVector Want = WantedShiftCm(Input, Wanted);
	FVector Off = Input.bSnap ? FVector::ZeroVector : ShiftCm - Want;
	ShiftSpeed = Input.bSnap ? FVector::ZeroVector : ShiftSpeed;
	const bool bLags = !Input.Score.bStanding && Want.SizeSquared() > ShiftCm.SizeSquared();
	const double ReturnSec = Jogs(Input) ? GJogReturnSec : GShiftHalfLifeSec;
	MurimHeroMath::DecaySpring(Off, ShiftSpeed, bLags ? GLagHalfLifeSec : ReturnSec, Input.Dt);
	ShiftCm = Want + Off;
	TranslatePelvis(ShiftCm);
}

/** How far the hips have to go up or down for this leg to be as long as in the clip, wherever its foot stands. */
double FMurimHeroPoser::ByOwnReachCm(int32 Side, const FMurimHeroPrint& Wanted, const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const FVector Ankle = Leg.FootOf(Wanted, Normal).GetLocation();
	const double Flat = FVector::DistSquared2D(Hip, Ankle);
	return Ankle.Z + FMath::Sqrt(FMath::Max(0.0, FMath::Square(ClipReachCm[Side]) - Flat)) - Hip.Z;
}

double FMurimHeroPoser::WantedPelvisCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                       const FVector (&Normals)[2]) const
{
	const double Left = Wanted[0].BallCm.Z - Input.Goals[0].LiftCm - Input.Goals[0].RollCm.Z;
	const double Right = Wanted[1].BallCm.Z - Input.Goals[1].LiftCm - Input.Goals[1].RollCm.Z;
	// Compared with where the clip has its feet, because a stair clip already stands on its own steps.
	double Off = 0.0;
	double Total = 0.0;
	double Higher[2] = {0.0, 0.0};
	const double Slopes = OnSlope(Input);
	const bool bCarries = CarriesThroughFlight(Input.Score);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FTransform& Foot = Component[Rig.Legs[Side].Foot];
		double Weight = 0.4 + Input.Goals[Side].Load;
		Higher[Side] = Wanted[Side].BallCm.Z - Rig.Legs[Side].PrintOf(Foot, FVector::UpVector).BallCm.Z;
		const bool bCounts = Input.Goals[Side].bPlanted || bCarries;
		if (Slopes > 0.0 && Input.Goals[Side].bPlanted)
		{
			Higher[Side] = FMath::Lerp(Higher[Side], ByOwnReachCm(Side, Wanted[Side], Normals[Side]), Slopes);
		}
		Higher[Side] *= bCounts ? 1.0 : 1.0 - OnLevel(Input);
		// Alone on a slab that lies a little higher or lower than she does, she stands as high over it as anywhere.
		Weight *= bCounts || !Input.Score.bWalks || !Input.Goals[1 - Side].bPlanted ? 1.0 : 1.0 - OnLevel(Input);
		Off += Higher[Side] * Weight;
		Total += Weight;
	}
	Off /= Total;
	// Standing between two levels she stays nearer the lower one.
	Off -= Input.Score.bStanding ? 0.25 * FMath::Abs(Higher[0] - Higher[1]) : 0.0;
	const double Hold = FMath::Min(Input.Goals[0].Hold, Input.Goals[1].Hold);
	double Want = FMath::Clamp(Off * Hold, -20.0, GMaxPelvisRiseCm);
	Want -= Input.Score.SinkCm;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		FMurimHeroPrint Print = Wanted[Side];
		const FVector Ahead = MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector();
		if (!Input.Score.bStanding && FVector::DotProduct(Print.BallCm - Hip, Ahead) < 5.0)
		{
			Print.PitchDeg = FMath::Min(Print.PitchDeg, -24.0); // A trailing heel comes up before the hips go down
		}
		const FVector Ankle = Leg.FootOf(Print, Normals[Side]).GetLocation();
		const double Flat = FVector::DistSquared2D(Hip, Ankle);
		const double Reach = ReachCm(Side);
		const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Flat));
		Want = FMath::Min(Want,
		                  FMath::Lerp(Want, Ankle.Z + Tall - Hip.Z, Input.Goals[Side].Hold * Input.Goals[Side].Load));
	}
	Want = FMath::Min(Want, PelvisAheadCm(Input, Wanted, Normals, Want));
	// On level ground the clip already sets the height. Feet on different levels need more.
	const double Below =
	    FMath::Max(FMath::Abs(Left - Right), -FMath::Min(Left, Right)); // Also with both on a lower step
	const double Deepest = FMath::Min(GMaxPelvisDropCm, GLevelPelvisDropCm + 0.6 * Below);
	return FMath::Clamp(Want, -Deepest, GMaxPelvisRiseCm);
}

/** A spring can lag on stairs or in a corner. Keep the planted ankle within reach as the heel rises. */
void FMurimHeroPoser::LimitHipsForSupport(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                          const FVector (&Normals)[2])
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		const bool bStep = Input.Score.bOnTreads || Wanted[Side].BallCm.Z <= -GHeelStepCm;
		if (!Goal.bPlanted || Goal.Hold < 1.0 || (!bStep && !JoggingTurn(Input)))
		{
			continue;
		}
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		const double Reach = FMurimHeroLegSolve::MaxReachCm(Leg);
		const auto Limit = [&](const FMurimHeroPrint& Print)
		{
			const FVector Ankle = Leg.FootOf(Print, Normals[Side]).GetLocation();
			const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - FVector::DistSquared2D(Ankle, Hip)));
			return Ankle.Z + Tall - Hip.Z;
		};
		const double Step = GHeelDegPerSec * Input.Dt;
		FMurimHeroPrint Mark = Wanted[Side];
		Mark.PitchDeg += FMath::Clamp(0.0, HeelLean[Side] - Step, HeelLean[Side] + Step);
		const double Level = Limit(Mark);
		Mark.PitchDeg = FMath::Max(FMurimHeroLegSolve::MostHeelUpDeg, Wanted[Side].PitchDeg + HeelLean[Side] - Step);
		const double High = FMath::Max(Level, Limit(Mark));
		if (!bStep && PelvisCm > High)
		{
			// Shift sideways just far enough to keep the planted ankle within reach.
			const FVector Ankle = Leg.FootOf(Mark, Normals[Side]).GetLocation();
			const double Tall = Hip.Z + PelvisCm - Ankle.Z;
			const double Near = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - Tall * Tall));
			const FVector Gap(Ankle.X - Hip.X, Ankle.Y - Hip.Y, 0.0);
			const FVector Lag = Gap.GetSafeNormal() * FMath::Clamp(Gap.Size() - Near, 0.0, GMostLagCm);
			ShiftCm += Lag;
			TranslatePelvis(Lag);
			continue;
		}
		PelvisCm = FMath::Min(PelvisCm, FMath::Max(-GMaxPelvisDropCm, High));
	}
}

void FMurimHeroPoser::PlaceFeet(const FMurimHeroPoseInput& Input)
{
	FMurimHeroPrint Wanted[2];
	FVector Normals[2];
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Rig.Legs[Side];
		ClipReachCm[Side] = FVector::Dist(Component[Leg.Thigh].GetLocation(), Component[Leg.Foot].GetLocation());
		OwnReachCm[Side] = ClipReachCm[Side] * OnLevel(Input);
	}
	const FQuat ToComponent = Input.ComponentToWorld.GetRotation().Inverse();
	const double ComponentYaw = MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		FMurimHeroPrint Print = Rig.Legs[Side].PrintOf(Component[Rig.Legs[Side].Foot], FVector::UpVector);
		FVector Ball = Input.ComponentToWorld.InverseTransformPosition(Goal.Print.BallCm);
		Ball += Input.ComponentToWorld.InverseTransformVectorNoScale(Goal.RollCm) + FVector(0.0, 0.0, Goal.LiftCm);
		// StepAir lets a planted foot rise before it follows the body. Ease the clip's horizontal pull the same way.
		const bool bPushingOff = Input.Score.Feet[Side].bAir && Goal.PushesOff();
		const double Grip = bPushingOff ? 1.0 - Goal.PushOffTravel() : Goal.Hold;
		const double Height = FMath::Lerp(Print.BallCm.Z, Ball.Z, Goal.Hold);
		Print.BallCm = FMath::Lerp(Print.BallCm, Ball, Grip);
		Print.BallCm.Z = Height;
		const double Yaw = Goal.Print.YawDeg - ComponentYaw;
		Print.YawDeg += FRotator::NormalizeAxis(Yaw - Print.YawDeg) * Grip;
		Print.PitchDeg += Goal.TipDeg * Goal.Hold;
		if (Goal.bPlanted)
		{
			Print.RollDeg *= 0.25;
		}
		Wanted[Side] = Print;
		Normals[Side] = FMath::Lerp(FVector::UpVector, ToComponent.RotateVector(Goal.Normal), Goal.Hold)
		                    .GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	}
	ShiftHips(Input, Wanted);
	const double Want = WantedPelvisCm(Input, Wanted, Normals);
	if (Input.bSnap)
	{
		PelvisCm = Want;
		PelvisSpeed = 0.0;
	}
	double Off = PelvisCm - Want;
	MurimHeroMath::DecaySpring(Off, PelvisSpeed,
	                           Off > 0.0                                              ? 0.025
	                           : Turns(Input) && Input.SpeedCmPerSec < GWalksCmPerSec ? 0.035
	                                                                                  : 0.06,
	                           Input.Dt);
	PelvisCm = FMath::Clamp(Want + Off, -GMaxPelvisDropCm, GMaxPelvisRiseCm);
	LimitHipsForSupport(Input, Wanted, Normals);
	TranslatePelvis(FVector(0.0, 0.0, PelvisCm));
	SolveLeg(Input, 0, Wanted[0], Normals[0]);
	SolveLeg(Input, 1, Wanted[1], Normals[1]);
	MarkFeetDirty();
}

void FMurimHeroPoser::MarkFeetDirty()
{
	if (Rig.Pelvis != INDEX_NONE)
	{
		DirtyBones[Rig.Pelvis] = 1;
	}
	for (const FMurimHeroLeg& Leg : Rig.Legs)
	{
		DirtyBones[Leg.Thigh] = 1;
		DirtyBones[Leg.Calf] = 1;
		DirtyBones[Leg.Foot] = 1;
		for (const int32 Bone : Leg.Followers)
		{
			DirtyBones[Bone] = 1;
		}
	}
}

double FMurimHeroPoser::ReachCm(int32 Side, double OwnCm) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	return FMath::Clamp(OwnCm, FMurimHeroLegSolve::SoftReachCm(Leg), FMurimHeroLegSolve::StraightCm(Leg));
}

double FMurimHeroPoser::OnLevel(const FMurimHeroPoseInput& Input)
{
	const FMurimHeroFootGoal& Left = Input.Goals[0];
	const FMurimHeroFootGoal& Right = Input.Goals[1];
	const FVector Off = Right.Print.BallCm - Left.Print.BallCm;
	const double Step = FMath::Max(FMath::Abs(FVector::DotProduct(Off, Left.Normal)),
	                               FMath::Abs(FVector::DotProduct(Off, Right.Normal)));
	const double Tilt = 1.0 - FMath::Min(Left.Normal.Z, Right.Normal.Z);
	return Input.Score.bOnTreads
	           ? 0.0
	           : FMath::Clamp(2.0 - Step / (Input.Score.bWalks ? GWalksOverCm : GOnePlaneCm), 0.0, 1.0) *
	                 FMath::Clamp(2.0 - Tilt / GLevelTilt, 0.0, 1.0);
}

/** From a paved street that hardly falls to a real slope. There the legs and not the root say how high she stands. */
double FMurimHeroPoser::OnSlope(const FMurimHeroPoseInput& Input)
{
	const double Tilt = 1.0 - FMath::Min(Input.Goals[0].Normal.Z, Input.Goals[1].Normal.Z);
	return Input.Score.bStanding || Input.Score.bSprints
	           ? 0.0
	           : OnLevel(Input) * MurimHeroMath::Ease((Tilt - GLeastSlopeTilt) / (GSlopeTilt - GLeastSlopeTilt));
}

FMurimHeroPoser::FSoon FMurimHeroPoser::ReadAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input,
                                                  int32 Side, double Sec) const
{
	FSoon Read;
	const double Known = OnLevel(Input);
	for (int32 Index = 0; Index < Input.Score.SampleCount && Input.Dt > 0.0; ++Index)
	{
		const FMurimHeroSample& Sample = Input.Score.Samples[Index];
		if (!Clips.Has(Sample.Clip) || !Clips.FeetOf(Sample.Clip).bMeasured)
		{
			continue;
		}
		const FMurimHeroClipFeet& Feet = Clips.FeetOf(Sample.Clip);
		const bool bLoop = Clips.Fact(Sample.Clip).bLoop;
		const double Now = Sample.Time01;
		const double Went = bLoop ? FMath::Frac(Now - Sample.EarlierTime01 + 0.5) - 0.5 : Now - Sample.EarlierTime01;
		const double Later = Now + FMath::Max(0.0, Went) / Input.Dt * Sec;
		const double Then = bLoop ? FMath::Frac(Later) : FMath::Min(1.0, Later);
		const double Weight = Sample.Weight * Known;
		const double HeelDeg = Feet.PrintAt(Side, Then).PitchDeg - Feet.PrintAt(Side, Now).PitchDeg;
		Read.HipsCm += FMath::Min(0.0, Feet.HipsAt(Then) - Feet.HipsAt(Now)) * Weight;
		Read.HeelDeg += FMath::Min(0.0, HeelDeg) * Weight;
		Read.ReachCm += Feet.ReachAt(Side, Then) * Weight;
	}
	return Read;
}

void FMurimHeroPoser::LookAhead(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input)
{
	LowHipsCm = 0.0;
	for (int32 Index = 0; Index < Input.Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Input.Score.Samples[Index];
		LowHipsCm += Sample.Weight * (Clips.Has(Sample.Clip) ? Clips.FeetOf(Sample.Clip).LowHipsCm : 0.0);
	}
	LowHipsCm -= FMath::Min(0.0, Input.Score.SinkCm);
	const double Fades = FMath::Pow(0.5, Input.Dt / GSoonHalfLifeSec);
	const auto Look = [&](int32 Side, double Sec, FSoon& Soon, FSoon& Old)
	{
		// The next clip knows nothing of a step that is under way. What the last one was about to do fades.
		Old = Input.bSnap ? FSoon{} : Input.Score.bNewSource ? Soon : Old;
		Old.HipsCm *= Fades;
		Old.HeelDeg *= Fades;
		Soon = ReadAhead(Clips, Input, Side, FMath::Min(Input.Goals[Side].StaySec, Sec));
		Soon.HipsCm = FMath::Min(Soon.HipsCm, Old.HipsCm);
		Soon.HeelDeg = FMath::Min(Soon.HeelDeg, Old.HeelDeg);
	};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Look(Side, GPelvisAheadSec, ForHips[Side], OldForHips[Side]);
		Look(Side, GHeelAheadSec, ForHeel[Side], OldForHeel[Side]);
	}
}

void FMurimHeroPoser::EaseReach(int32 Side, const FVector& Hip, const FVector& Normal, double Share,
                                FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	// Near full stretch a knee straightens faster and faster. A foot in the air can arrive there gently.
	const FVector Off = Leg.FootOf(InOutPrint, Normal).GetLocation() - Hip;
	const double Far = Off.Size();
	const double From = Leg.LengthCm() * 0.92;
	const double Room = FMurimHeroLegSolve::SoftReachCm(Leg) - From;
	if (Far > From)
	{
		// As far as the clip itself stretches the leg it is gentle already.
		const double Eased =
		    FMath::Max(From + Room * (1.0 - FMath::Exp((From - Far) / Room)), FMath::Min(Far, OwnReachCm[Side]));
		InOutPrint.BallCm += Off * ((Eased / Far - 1.0) * Share);
	}
}

void FMurimHeroPoser::LevelToes(const FMurimHeroLeg& Leg, double HeightCm, const FVector& Normal, double Share)
{
	// The toe joint gives as the heel comes up, so the toes lie along the ground instead of going through it.
	FTransform& Ball = Component[Leg.Ball];
	const double Pitch = Leg.ToePitchDeg(Ball.GetRotation(), Normal);
	const double Lowest =
	    -FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(HeightCm / FMurimHeroRig::ToeAheadCm, 0.0, 1.0)));
	if (Pitch >= Lowest || Pitch < -170.0)
	{
		return;
	}
	const double Give = FMath::Min(Lowest - Pitch, GMostToeBendDeg) * Share;
	const FVector Side =
	    (Component[Leg.Foot].GetRotation() * Leg.FlatFromFoot.Inverse()).RotateVector(FVector::RightVector);
	const FQuat Up(Side, -FMath::DegreesToRadians(Give));
	const FVector At = Ball.GetLocation();
	for (const int32 Bone : Leg.Followers)
	{
		if (Bone == Leg.Ball || Rig.Parents[Bone] == Leg.Ball)
		{
			Component[Bone].SetRotation((Up * Component[Bone].GetRotation()).GetNormalized());
			Component[Bone].SetLocation(At + Up.RotateVector(Component[Bone].GetLocation() - At));
		}
	}
}

double FMurimHeroPoser::PassingPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                        const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const double BodyZ = Input.ComponentToWorld.GetLocation().Z;
	FMurimHeroPrint Try = Print;
	// Over an edge with the foot kicked up there may be no room left between it and the hips. Then the toes come up.
	const auto Fits = [&](double PitchDeg)
	{
		Try.PitchDeg = PitchDeg;
		return FVector::Dist(Hip, Leg.FootOf(Try, Normal).GetLocation()) >= FMurimHeroLegSolve::MinReachCm(Leg);
	};
	double Pitch = Print.PitchDeg;
	if (Goal.UnderToesCm - BodyZ > Print.BallCm.Z - 1.0 && Pitch < GFlatEnoughDeg && !Fits(Pitch))
	{
		double Steep = Pitch;
		Pitch = GFlatEnoughDeg;
		for (int32 Halving = 0; Halving < 7; ++Halving)
		{
			const double Middle = 0.5 * (Steep + Pitch);
			(Fits(Middle) ? Pitch : Steep) = Middle;
		}
	}
	// Down a step the toes go first while the heel still has the upper one under it.
	// It looks ahead to where the ball will be, because a heel cannot come up at once.
	const bool bLands = Goal.LandSec >= 0.0 && Goal.LandSec < GHeelOverStepSec;
	const FVector Land = Input.ComponentToWorld.InverseTransformPosition(Goal.LandCm);
	const auto PlaneUnder = [&Normal](const FVector& At, const FVector& Through)
	{ return Through.Z - ((At.X - Through.X) * Normal.X + (At.Y - Through.Y) * Normal.Y) / FMath::Max(Normal.Z, 0.3); };
	// Both along the slope she walks on, which has tilted the foot already.
	const double Level = bLands ? FMath::Min(Print.BallCm.Z, PlaneUnder(Print.BallCm, Land)) : Print.BallCm.Z;
	const FVector Along = MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector();
	const FVector Heel = Print.BallCm - Along * FMurimHeroRig::HeelToBallCm;
	const double Step = Goal.UnderHeelCm - BodyZ - PlaneUnder(Heel, FVector(Print.BallCm.X, Print.BallCm.Y, Level));
	const double HeelUp = (Step + 0.5) / FMurimHeroRig::HeelToBallCm;
	if (Step > GHeelStepCm && Goal.Hold >= 1.0)
	{
		Pitch = FMath::Min(Pitch, -FMath::RadiansToDegrees(FMath::Asin(FMath::Min(HeelUp, 0.85))));
	}
	return Pitch;
}

double FMurimHeroPoser::HeelPitchDeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                     const FVector& Normal) const
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const double Reach = ReachCm(Side);
	FMurimHeroPrint Now = Print;
	Now.PitchDeg =
	    Goal.bPlanted ? FMath::Clamp(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg, 28.0) : Print.PitchDeg;
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
	// A hair's breadth short of the ground is no reason to bring a heel up.
	const double Near = Reach + (Goal.bPlanted ? GShortByCm : 0.0);
	const bool bReached = Goal.bPlanted && Turns(Input) ? FMurimHeroLegSolve::LeanBesideHer(Leg, Hip, Normal, Near, Now)
	                                                    : FMurimHeroLegSolve::LeanToReach(Leg, Hip, Normal, Near, Now);
	if (!bReached && FVector::DotProduct(Now.BallCm - Hip, Moves) < 0.0)
	{
		// Left too far behind, as it lets go. The heel stays up, or the knee would snap straight in one frame.
		Now.PitchDeg = FMath::Min(Now.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg);
	}
	FMurimHeroPrint Then = Now;
	Then.BallCm -= Moves * FMath::Min(Goal.StaySec, GHeelAheadSec);
	if (!Goal.bPlanted)
	{
		return PassingPitchDeg(Input, Side, Now, Normal);
	}
	if (FVector::DotProduct(Then.BallCm - Hip, Moves) >= 0.0)
	{
		return Now.PitchDeg;
	}
	// The clip brings its heel up in time for its own step. Only what this one needs beyond that is added.
	Then.PitchDeg += ForHeel[Side].HeelDeg;
	const double Itself = Then.PitchDeg;
	const FVector HipThen = Hip + FVector(0.0, 0.0, ForHeel[Side].HipsCm);
	const double ReachThen = FMath::Max(Reach, ReachCm(Side, ForHeel[Side].ReachCm));
	const bool bReaches = FMurimHeroLegSolve::LeanToReach(Leg, HipThen, Normal, ReachThen, Then);
	const double Needs = bReaches ? Then.PitchDeg : FMath::Min(Itself, FMurimHeroLegSolve::MostHeelUpDeg);
	return FMath::Max(Now.PitchDeg + Needs - Itself, FMath::Min(Now.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg));
}

/** A foot in the air stays over the ground under it, however the leg bends or stretches. */
void FMurimHeroPoser::KeepOffGround(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
                                    FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const double Hang = -InOutPrint.PitchDeg - GMostToeBendDeg; // What the toe joint cannot give
	const double Room = FMurimHeroRig::ToeAheadCm * FMath::Sin(FMath::DegreesToRadians(FMath::Clamp(Hang, 0.0, 90.0)));
	InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, Wanted.BallCm.Z - Goal.LiftCm + Room * Goal.Hold);
	if (Goal.UnderToesCm > FMurimHeroFootGoal::NoGround && Goal.Hold >= 1.0)
	{
		// A leg at full stretch pulls the foot down as it follows. It may not lay a lifted one on the ground again.
		const double GroundZ = Goal.UnderToesCm - Input.ComponentToWorld.GetLocation().Z;
		const double Clear = FMath::Clamp(Wanted.BallCm.Z - GroundZ, 0.0, GStretchedClearCm);
		InOutPrint.BallCm.Z = FMath::Max(InOutPrint.BallCm.Z, GroundZ + FMath::Max(Room, Clear));
	}
}

/**
 * As the toes clear a riser the ground under them can fall a whole tread in one frame. Near full stretch even
 * another centimetre at the ankle can straighten the knee at once. Limit extension at the joint, after the heel
 * has turned, and let the leg finish reaching as it lands. This never lowers a foot or moves one in support.
 */
void FMurimHeroPoser::EaseOverEdge(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                                   FMurimHeroPrint& InOutPrint) const
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const bool bOverEdge = FMath::Max(Goal.UnderHeelCm, Goal.UnderToesCm) > Goal.LandCm.Z + GStepBelowCm;
	if (Input.bSnap || LastReachSq[Side] <= 0.0 || Goal.Hold < 1.0 || Goal.LandSec < 0.0 ||
	    (!Input.Score.bOnTreads && !bOverEdge))
	{
		return;
	}
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FVector ToAnkle = Leg.FootOf(InOutPrint, Normal).GetLocation() - Component[Leg.Thigh].GetLocation();
	const double Rate = Input.Score.bWalks     ? GWalkExtendDegPerSec
	                    : Input.Score.bSprints ? GSprintExtendDegPerSec
	                                           : GJogExtendDegPerSec;
	// The law of cosines, with zero degrees at a straight knee.
	const double Base = FMath::Square(Leg.ThighCm) + FMath::Square(Leg.CalfCm);
	const double Twice = 2.0 * Leg.ThighCm * Leg.CalfCm;
	const double Last = FMath::Acos(FMath::Clamp((LastReachSq[Side] - Base) / Twice, -1.0, 1.0));
	const double Next = FMath::Max(0.0, Last - FMath::DegreesToRadians(Rate * Input.Dt));
	const double Soft = FMurimHeroLegSolve::SoftReachCm(Leg);
	const double MaxSq = FMath::Min(Base + Twice * FMath::Cos(Next), Soft * Soft);
	if (ToAnkle.SizeSquared() <= MaxSq)
	{
		return;
	}
	const double Length = ToAnkle.Size();
	const double Far = FMath::Min(Length, Input.Score.bWalks ? FMurimHeroLegSolve::MaxReachCm(Leg) : Soft);
	const double Share = FMath::Min(1.0, Goal.LandSec / GFinishReachingSec);
	const double Reach = FMath::Lerp(Far, FMath::Sqrt(MaxSq), Share);
	FVector Move = ToAnkle * (Reach / Length - 1.0);
	Move.Z = FMath::Max(0.0, Move.Z);
	InOutPrint.BallCm += Move;
}

void FMurimHeroPoser::RollHeel(const FMurimHeroPoseInput& Input, int32 Side, const FVector& Normal,
                               FMurimHeroPrint& InOutPrint)
{
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const double LeanedDeg = HeelPitchDeg(Input, Side, InOutPrint, Normal);
	const double Step = GHeelDegPerSec * Input.Dt;
	// A heel that came up to keep its foot in reach goes down again slowly once that has left the ground.
	// A heel clearing the last edge on the way down has to come back before the body lands on it.
	const bool bDown = Input.Score.bOnTreads && Goal.LandSec >= 0.0 && Goal.LandSec < GHeelOverStepSec &&
	                   Goal.LandCm.Z + GHeelStepCm < Input.ComponentToWorld.GetLocation().Z;
	const double Back = (Goal.bPlanted || bDown ? GHeelDegPerSec : GHeelBackDegPerSec) * Input.Dt;
	const double Extra =
	    Input.bSnap ? LeanedDeg - InOutPrint.PitchDeg
	                : FMath::Clamp(LeanedDeg - InOutPrint.PitchDeg, HeelLean[Side] - Step, HeelLean[Side] + Back);
	HeelLean[Side] = Extra;
	InOutPrint.PitchDeg += HeelLean[Side];
	if (Goal.bComesBack && !Input.bSnap)
	{
		// The clip would have it down already. The sole levels out on the way instead of at once.
		const double Last = Result.Prints[Side].PitchDeg;
		const double Turn = GComesBackDegPerSec * Input.Dt;
		InOutPrint.PitchDeg = FMath::Clamp(InOutPrint.PitchDeg, Last - Turn, Last + Turn);
	}
}

void FMurimHeroPoser::SolveLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
                               const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	FMurimHeroPrint Print = Wanted;
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const FVector Ankle = Leg.FootOf(Print, Normal).GetLocation();
	double FoldCm = 0.0;
	if (!Goal.bPlanted)
	{
		// The swing may ask for more fold than a knee has, or to pass over the hip on a steep climb. Pass lower.
		const double Least = FMurimHeroLegSolve::MinReachCm(Leg);
		const double Under = FMath::Sqrt(FMath::Max(0.0, Least * Least - FVector::DistSquared2D(Hip, Ankle)));
		FoldCm = FMath::Max(0.0, Ankle.Z - (Hip.Z - FMath::Max(Under, GAnkleUnderHipCm)));
		Print.BallCm.Z -= FoldCm;
		// Comes in after the lift and is gone again before the strike, so it never moves a foot at either end.
		Softness[Side] = FMath::Min(1.0 - Goal.Load, Softness[Side] + Input.Dt * GSoftenPerSec);
		EaseReach(Side, Hip, Normal, Softness[Side], Print);
		KeepOffGround(Input, Side, Wanted, Print);
	}
	else
	{
		Softness[Side] = 0.0;
	}
	RollHeel(Input, Side, Normal, Print);
	if (!Goal.bPlanted)
	{
		// One that lifts off behind her gives way at once, or the knee would snap straight as she draws away from it.
		const FVector Off = Leg.FootOf(Print, Normal).GetLocation() - Hip;
		const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
		if (FVector::DotProduct(Off, Moves) < 0.0)
		{
			Print.BallCm += Off * (FMath::Min(1.0, ReachCm(Side) / FMath::Max(Off.Size(), 1.0)) - 1.0) * OnLevel(Input);
		}
		EaseOverEdge(Input, Side, Normal, Print);
		// With the toes pointing down, the outside of the sandal extends past the flat sole probe.
		if (Print.PitchDeg < -60.0 && Goal.UnderToesCm > FMurimHeroFootGoal::NoGround && Goal.Hold >= 1.0)
		{
			const double Hanging = MurimHeroMath::Ease((-Print.PitchDeg - 60.0) / 32.0);
			const double Ground = Goal.UnderToesCm - Input.ComponentToWorld.GetLocation().Z;
			Print.BallCm.Z = FMath::Max(Print.BallCm.Z, Ground + GHangingToeCm * Hanging);
		}
	}
	FMurimHeroLegSolve::Apply(Rig, Leg, Leg.FootOf(Print, Normal), Posed, Component);
	LastReachSq[Side] = FVector::DistSquared(Hip, Component[Leg.Foot].GetLocation());

	// Over the ground it is above now. On the way down that is still the upper step, not the one it is aimed at.
	// On the way up the lifted foot can run out of room under the hip. Without a tread below the toes,
	// lower the assumed ground by the same amount so the toes stay in their swing.
	const double BodyZ = Input.ComponentToWorld.GetLocation().Z;
	const bool bClimbing = Input.Score.bOnTreads && Goal.LandSec >= 0.0 && Goal.LandCm.Z > BodyZ + GHeelStepCm;
	const double LowerCm = bClimbing && Goal.UnderToesCm == FMurimHeroFootGoal::NoGround ? FoldCm : 0.0;
	const double GroundZ = FMath::Max(Wanted.BallCm.Z - Goal.LiftCm - LowerCm, Goal.UnderToesCm - BodyZ);
	LevelToes(Leg, Print.BallCm.Z - GroundZ, Normal, Goal.Hold);
	ReportLeg(Input, Side, Print, Normal);
}

/** Measures the foot that was really made, in the world, instead of repeating the goal. */
void FMurimHeroPoser::ReportLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Print,
                                const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	const FVector Hip = Component[Leg.Thigh].GetLocation(); // Bending the leg leaves it where it is
	const double MostCm = FMath::Max(FMurimHeroLegSolve::MaxReachCm(Leg), ReachCm(Side));
	const bool bReached = FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()) <= MostCm + GShortByCm;
	const FMurimHeroPrint Made = Leg.PrintOf(Component[Leg.Foot], Normal);
	Result.Prints[Side] = Made;
	Result.Prints[Side].BallCm = Input.ComponentToWorld.TransformPosition(Made.BallCm);
	Result.Prints[Side].YawDeg =
	    Made.YawDeg + MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	FMurimHeroPrint Tiptoe = Print;
	Tiptoe.PitchDeg = FMath::Min(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg);
	const double Far = FMath::Min(FVector::Dist(Hip, Leg.FootOf(Tiptoe, Normal).GetLocation()),
	                              FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()));
	Result.SlackCm[Side] = MostCm - Far;
	Result.bOutOfReach[Side] = Goal.bPlanted && !bReached;
	Result.bPlanted[Side] = Goal.bPlanted && bReached && Goal.Hold >= 1.0;
}

void FMurimHeroPoser::WriteFinalLocal()
{
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		const FTransform Local = !DirtyBones[Bone] ? Posed[Bone]
		                         : Parent == INDEX_NONE
		                             ? Component[Bone]
		                             : Component[Bone].GetRelativeTransform(Component[Parent]);
		if (ensureMsgf(Finite(Local), TEXT("The hero's pose is not finite at %s."), *Rig.Names[Bone].ToString()))
		{
			FinalLocal[Bone] = Local;
		}
	}
}

void FMurimHeroPoser::Evaluate(const FMurimHeroClipSet& Clips, const FMurimHeroPoseInput& Input, FSampler Sampler)
{
	if (Rig.Num() == 0 || (Input.Dt <= 0.0 && Result.bValid && !Input.bSnap))
	{
		return; // Paused: the last pose stands
	}
	Mix(Clips, Input.Score, false, Sampler, Target);
	if (Input.bSnap || PosesSeen == 0)
	{
		Carries.Init(FCarry{}, Rig.Num());
		PosesSeen = 0;
	}
	else if (Input.Score.bNewSource && Input.Dt > 0.0)
	{
		BeginCarry(Clips, Input, Sampler);
	}
	ApplyCarry(Input.Dt);
	Swap(OlderPosed, LastPosed);
	LastPosed = Posed;
	LastDt = FMath::Max(Input.Dt, 1.0e-3);
	++PosesSeen;

	if (DirtyBones.Num() == BaseDirtyBones.Num() && !DirtyBones.IsEmpty())
	{
		FMemory::Memcpy(DirtyBones.GetData(), BaseDirtyBones.GetData(), DirtyBones.Num());
	}
	Compose(Input);
	if (Input.bUseFeet && Rig.IsUsable())
	{
		LookAhead(Clips, Input);
		PlaceFeet(Input);
	}
	else
	{
		LastReachSq[0] = LastReachSq[1] = 0.0;
	}
	Hair.Step(Rig, FMurimHeroHairInput{Input.ComponentToWorld, Input.WindCmPerSec2, Input.bSnap ? 0.0 : Input.Dt},
	          Posed, Component);
	WriteFinalLocal();
	Result.bScorePlanted[0] = Input.Score.Feet[0].WantsGround();
	Result.bScorePlanted[1] = Input.Score.Feet[1].WantsGround();
	Result.bValid = true;
}
