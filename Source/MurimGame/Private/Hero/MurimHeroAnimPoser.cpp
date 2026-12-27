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
constexpr double GAnkleUnderHipCm = 16.0;
constexpr double GMostToeBendDeg = 62.0;
constexpr double GFlatEnoughDeg = -15.0;
constexpr double GHeelOverStepSec = 0.08;
constexpr double GStretchedClearCm = 2.6;
constexpr double GHeelStepCm = 2.5; // Ground this far over the plane the foot lands on is a step, not paving
constexpr double GFallFadePerSec = 7.0;
constexpr double GSoftenPerSec = 9.0;
constexpr double GPelvisAheadSec = 0.12;
constexpr double GLandAheadSec = 0.04;
constexpr double GHeelAheadSec = 0.05;
constexpr double GPushOffPitchDeg = -52.0; // The heel on the last frame of a long stride
constexpr double GMostAheadDropCm = 14.0;
constexpr double GPassingReach = 0.22; // Of the leg, between the hips and an ankle in the air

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
	for (int32 Index = 0; Index < Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Score.Samples[Index];
		if (Sample.Clip == EMurimHeroClip::Count || !Clips.Has(Sample.Clip))
		{
			continue;
		}
		const double Time01 = bEarlier ? Sample.EarlierTime01 : Sample.Time01;
		TArray<FTransform>& To = Total > 0.0 ? Scratch : Out;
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
		if (&To == &Out)
		{
			continue;
		}
		const float Share = static_cast<float>(Sample.Weight / Total);
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			Out[Bone].BlendWith(Scratch[Bone], Share);
		}
	}
	if (Total <= 0.0)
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
	const double WantLead = Input.TorsoLeadDeg * Input.Score.LeadShare;
	double Off = Input.bSnap ? 0.0 : LeadDeg - WantLead;
	MurimHeroMath::DecaySpring(Off, LeadSpeed, 0.03, Input.Dt);
	LeadDeg = WantLead + Off;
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
			LevelHead(Component[Bone], Facing + LeadDeg, Input.SpeedCmPerSec);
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
		if (Goal.bPlanted)
		{
			Then.BallCm -= Moves * FMath::Min(Goal.StaySec, GPelvisAheadSec);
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
		const double Reach = FMurimHeroLegSolve::SoftReachCm(Leg);
		const double Tall = FMath::Sqrt(FMath::Max(0.0, Reach * Reach - FVector::DistSquared2D(Hip, Ankle)));
		Ahead = FMath::Min(Ahead, Ankle.Z + Tall - Hip.Z);
	}
	return FMath::Max(Ahead, Lowest);
}

FVector FMurimHeroPoser::WantedShiftCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2]) const
{
	if (!Input.Score.bStanding)
	{
		return FVector::ZeroVector;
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

void FMurimHeroPoser::ShiftHips(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2])
{
	const FVector Want = WantedShiftCm(Input, Wanted);
	FVector Off = Input.bSnap ? FVector::ZeroVector : ShiftCm - Want;
	ShiftSpeed = Input.bSnap ? FVector::ZeroVector : ShiftSpeed;
	MurimHeroMath::DecaySpring(Off, ShiftSpeed, GShiftHalfLifeSec, Input.Dt);
	ShiftCm = Want + Off;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.UnderPelvis[Bone])
		{
			Component[Bone].AddToTranslation(ShiftCm);
		}
	}
}

double FMurimHeroPoser::WantedPelvisCm(const FMurimHeroPoseInput& Input, const FMurimHeroPrint (&Wanted)[2],
                                       const FVector (&Normals)[2]) const
{
	const double Left = Wanted[0].BallCm.Z - Input.Goals[0].LiftCm;
	const double Right = Wanted[1].BallCm.Z - Input.Goals[1].LiftCm;
	// Compared with where the clip has its feet, because a stair clip already stands on its own steps.
	double Off = 0.0;
	double Total = 0.0;
	double Higher[2] = {0.0, 0.0};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FTransform& Foot = Component[Rig.Legs[Side].Foot];
		const double Weight = 0.4 + Input.Goals[Side].Load;
		Higher[Side] = Wanted[Side].BallCm.Z - Rig.Legs[Side].PrintOf(Foot, FVector::UpVector).BallCm.Z;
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
		const double Reach = FMurimHeroLegSolve::SoftReachCm(Leg);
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

void FMurimHeroPoser::PlaceFeet(const FMurimHeroPoseInput& Input)
{
	FMurimHeroPrint Wanted[2];
	FVector Normals[2];
	const FQuat ToComponent = Input.ComponentToWorld.GetRotation().Inverse();
	const double ComponentYaw = MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootGoal& Goal = Input.Goals[Side];
		FMurimHeroPrint Print = Rig.Legs[Side].PrintOf(Component[Rig.Legs[Side].Foot], FVector::UpVector);
		FVector Ball = Input.ComponentToWorld.InverseTransformPosition(Goal.Print.BallCm);
		Ball.Z += Goal.LiftCm;
		Print.BallCm = FMath::Lerp(Print.BallCm, Ball, Goal.Hold);
		const double Yaw = Goal.Print.YawDeg - ComponentYaw;
		Print.YawDeg += FRotator::NormalizeAxis(Yaw - Print.YawDeg) * Goal.Hold;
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
	MurimHeroMath::DecaySpring(Off, PelvisSpeed, Off > 0.0 ? 0.025 : 0.06, Input.Dt);
	PelvisCm = FMath::Clamp(Want + Off, -GMaxPelvisDropCm, GMaxPelvisRiseCm);
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		if (Rig.UnderPelvis[Bone])
		{
			Component[Bone].AddToTranslation(FVector(0.0, 0.0, PelvisCm));
		}
	}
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

void FMurimHeroPoser::EaseReach(const FMurimHeroLeg& Leg, const FVector& Hip, const FVector& Normal, double Share,
                                FMurimHeroPrint& InOutPrint) const
{
	// Near full stretch a knee straightens faster and faster. A foot in the air can arrive there gently.
	const FVector Off = Leg.FootOf(InOutPrint, Normal).GetLocation() - Hip;
	const double Far = Off.Size();
	const double From = Leg.LengthCm() * 0.92;
	const double Room = FMurimHeroLegSolve::SoftReachCm(Leg) - From;
	if (Far > From)
	{
		const double Eased = From + Room * (1.0 - FMath::Exp((From - Far) / Room));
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
	const double Reach = FMurimHeroLegSolve::SoftReachCm(Leg);
	FMurimHeroPrint Now = Print;
	Now.PitchDeg =
	    Goal.bPlanted ? FMath::Clamp(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg, 28.0) : Print.PitchDeg;
	FMurimHeroLegSolve::LeanToReach(Leg, Hip, Normal, Reach, Now);
	const FVector Moves = Input.ComponentToWorld.InverseTransformVector(Input.VelocityCmPerSec);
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
	const bool bReaches = FMurimHeroLegSolve::LeanToReach(Leg, Hip, Normal, Reach, Then);
	return bReaches ? Then.PitchDeg : FMurimHeroLegSolve::MostHeelUpDeg;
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

void FMurimHeroPoser::SolveLeg(const FMurimHeroPoseInput& Input, int32 Side, const FMurimHeroPrint& Wanted,
                               const FVector& Normal)
{
	const FMurimHeroLeg& Leg = Rig.Legs[Side];
	const FMurimHeroFootGoal& Goal = Input.Goals[Side];
	FMurimHeroPrint Print = Wanted;
	const FVector Hip = Component[Leg.Thigh].GetLocation();
	const FVector Ankle = Leg.FootOf(Print, Normal).GetLocation();
	if (!Goal.bPlanted)
	{
		// The swing may ask for more fold than a knee has, or to pass over the hip on a steep climb. Pass lower.
		const double Least = FMurimHeroLegSolve::MinReachCm(Leg);
		const double Under = FMath::Sqrt(FMath::Max(0.0, Least * Least - FVector::DistSquared2D(Hip, Ankle)));
		Print.BallCm.Z -= FMath::Max(0.0, Ankle.Z - (Hip.Z - FMath::Max(Under, GAnkleUnderHipCm)));
		// Comes in after the lift and is gone again before the strike, so it never moves a foot at either end.
		Softness[Side] = FMath::Min(1.0 - Goal.Load, Softness[Side] + Input.Dt * GSoftenPerSec);
		EaseReach(Leg, Hip, Normal, Softness[Side], Print);
		KeepOffGround(Input, Side, Wanted, Print);
	}
	else
	{
		Softness[Side] = 0.0;
	}
	const double LeanedDeg = HeelPitchDeg(Input, Side, Print, Normal);
	const double Step = GHeelDegPerSec * Input.Dt;
	const double Extra = Input.bSnap
	                         ? LeanedDeg - Print.PitchDeg
	                         : FMath::Clamp(LeanedDeg - Print.PitchDeg, HeelLean[Side] - Step, HeelLean[Side] + Step);
	HeelLean[Side] = Extra;
	Print.PitchDeg += HeelLean[Side];
	if (Goal.bComesBack && !Input.bSnap)
	{
		// The clip would have it down already. The sole levels out on the way instead of at once.
		const double Last = Result.Prints[Side].PitchDeg;
		const double Turn = GComesBackDegPerSec * Input.Dt;
		Print.PitchDeg = FMath::Clamp(Print.PitchDeg, Last - Turn, Last + Turn);
	}
	const bool bReached =
	    FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()) <= FMurimHeroLegSolve::MaxReachCm(Leg) + 0.05;
	FMurimHeroLegSolve::Apply(Rig, Leg, Leg.FootOf(Print, Normal), Posed, Component);

	// Over the ground it is above now. On the way down that is still the upper step, not the one it is aimed at.
	const double GroundZ =
	    FMath::Max(Wanted.BallCm.Z - Goal.LiftCm, Goal.UnderToesCm - Input.ComponentToWorld.GetLocation().Z);
	LevelToes(Leg, Print.BallCm.Z - GroundZ, Normal, Goal.Hold);
	// Measure the foot that was really made, in the world, instead of repeating the goal.
	const FMurimHeroPrint Made = Leg.PrintOf(Component[Leg.Foot], Normal);
	Result.Prints[Side] = Made;
	Result.Prints[Side].BallCm = Input.ComponentToWorld.TransformPosition(Made.BallCm);
	Result.Prints[Side].YawDeg =
	    Made.YawDeg + MurimHeroMath::YawOf(Input.ComponentToWorld.GetRotation().GetForwardVector());
	FMurimHeroPrint Tiptoe = Print;
	Tiptoe.PitchDeg = FMath::Min(Print.PitchDeg, FMurimHeroLegSolve::MostHeelUpDeg);
	const double Far = FMath::Min(FVector::Dist(Hip, Leg.FootOf(Tiptoe, Normal).GetLocation()),
	                              FVector::Dist(Hip, Leg.FootOf(Print, Normal).GetLocation()));
	Result.SlackCm[Side] = FMurimHeroLegSolve::MaxReachCm(Leg) - Far;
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
		PlaceFeet(Input);
	}
	Hair.Step(Rig, FMurimHeroHairInput{Input.ComponentToWorld, Input.WindCmPerSec2, Input.bSnap ? 0.0 : Input.Dt},
	          Posed, Component);
	WriteFinalLocal();
	Result.bScorePlanted[0] = Input.Score.Feet[0].WantsGround();
	Result.bScorePlanted[1] = Input.Score.Feet[1].WantsGround();
	Result.bValid = true;
}
