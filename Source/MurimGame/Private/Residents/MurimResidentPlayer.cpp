#include "Residents/MurimResidentPlayer.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"

namespace
{
constexpr double KeysPerSec = 30.0;
constexpr double GaitBlendSec = 0.16;
constexpr double DoorBlendSec = 0.18;
constexpr double StumbleBlendSec = 0.12;
constexpr double UsualBlendSec = 0.25;
constexpr double EdgeShare = 1.0e-6;
constexpr double UsualTurnLeftDeg = 30.0;
constexpr int32 MostLayers = 4;
constexpr double MostLagSec = 0.12; // Between the rules and a pose that is made in every frame

double BlendFor(EMurimResidentMove From, EMurimResidentMove To)
{
	switch (To)
	{
	case EMurimResidentMove::StumbleF:
	case EMurimResidentMove::StumbleB:
	case EMurimResidentMove::StumbleL:
	case EMurimResidentMove::StumbleR:
		return StumbleBlendSec;
	case EMurimResidentMove::DoorPush:
	case EMurimResidentMove::DoorPull:
	case EMurimResidentMove::DoorSlide:
		return DoorBlendSec;
	default:
		return MurimResidentMoves::IsGait(From) || MurimResidentMoves::IsGait(To) ? GaitBlendSec : UsualBlendSec;
	}
}

FMurimResidentClip::FKey Between(const FMurimResidentClip::FKey& A, const FMurimResidentClip::FKey& B, double Alpha)
{
	FMurimResidentClip::FKey Out;
	Out.Sole.Print.PlaceCm = FMath::Lerp(A.Sole.Print.PlaceCm, B.Sole.Print.PlaceCm, Alpha);
	Out.Sole.Print.YawDeg =
	    A.Sole.Print.YawDeg + FMath::FindDeltaAngleDegrees(A.Sole.Print.YawDeg, B.Sole.Print.YawDeg) * Alpha;
	Out.Sole.PitchDeg = FMath::Lerp(A.Sole.PitchDeg, B.Sole.PitchDeg, Alpha);
	Out.Sole.LiftCm = FMath::Lerp(A.Sole.LiftCm, B.Sole.LiftCm, Alpha);
	Out.HipCm = FMath::Lerp(A.HipCm, B.HipCm, Alpha);
	return Out;
}
} // namespace

// --- One clip ------------------------------------------------------------------------------------------------------

void FMurimResidentClip::Track(const FMurimResidentRig& Rig)
{
	if (!Keys[0].IsEmpty() || !Sequence || !Sequence->GetSkeleton())
	{
		return;
	}
	const FReferenceSkeleton& Joints = Sequence->GetSkeleton()->GetReferenceSkeleton();
	const int32 Count = FMath::Max(1, FMath::RoundToInt32(LengthSec * KeysPerSec));
	const TCHAR* const Names[2][3] = {{TEXT("thigh_l"), TEXT("foot_l"), TEXT("ball_l")},
	                                  {TEXT("thigh_r"), TEXT("foot_r"), TEXT("ball_r")}};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const int32 Thigh = Joints.FindBoneIndex(Names[Side][0]);
		const int32 Foot = Joints.FindBoneIndex(Names[Side][1]);
		const int32 Ball = Joints.FindBoneIndex(Names[Side][2]);
		Keys[Side].Reserve(Count + 1);
		for (int32 Index = 0; Index <= Count; ++Index)
		{
			const double Sec = LengthSec * Index / Count;
			FKey& Key = Keys[Side].AddDefaulted_GetRef();
			Key.Sole = Rig.ReadSole(Side, FMurimResidentRig::SampleJoint(*Sequence, Foot, Sec),
			                        FMurimResidentRig::SampleJoint(*Sequence, Ball, Sec));
			Key.HipCm = Rig.HipOf(Side, FMurimResidentRig::SampleJoint(*Sequence, Thigh, Sec));
		}
	}
}

FMurimResidentClip::FKey FMurimResidentClip::At(int32 Side, double Share01) const
{
	const TArray<FKey>& Track = Keys[Side];
	if (Track.IsEmpty())
	{
		return FKey{};
	}
	const double Exact = FMath::Clamp(Share01, 0.0, 1.0) * (Track.Num() - 1);
	const int32 Index = FMath::Min(FMath::FloorToInt32(Exact), Track.Num() - 1);
	return Between(Track[Index], Track[FMath::Min(Index + 1, Track.Num() - 1)], Exact - Index);
}

void FMurimResidentClip::Ask(int32 Side, double Share01, FMurimResidentFootAsk& Out) const
{
	const FKey Now = At(Side, Share01);
	Out.Now = Now.Sole.Print;
	Out.Landing = Out.Now;
	Out.PitchDeg = Now.Sole.PitchDeg;
	Out.LiftCm = FMath::Max(0.0, Now.Sole.LiftCm);
	const TArray<FMurimResidentPlant>& Plants = Spec.Plant[Side];
	double Lifted = 0.0;
	double Lands = -1.0;
	for (const FMurimResidentPlant& Plant : Plants)
	{
		for (const double Turn : {-1.0, 0.0, 1.0})
		{
			if (Turn != 0.0 && !Spec.bLoop)
			{
				continue;
			}
			const double From = Plant.From01 + Turn;
			const double To = Plant.To01 + Turn;
			if (Share01 >= From - EdgeShare && Share01 <= To + EdgeShare)
			{
				Out.bPlanted = true;
				Out.LiftCm = 0.0;
				return;
			}
			Lifted = To < Share01 ? FMath::Max(Lifted == 0.0 ? To : Lifted, To) : Lifted;
			Lands = From > Share01 && (Lands < 0.0 || From < Lands) ? From : Lands;
		}
	}
	Out.bPlanted = false;
	Out.bFree = Lands < 0.0;
	if (!Out.bFree)
	{
		Out.Landing = At(Side, Lands > 1.0 ? Lands - 1.0 : Lands).Sole.Print;
		Out.Swing01 = FMath::Clamp((Share01 - Lifted) / FMath::Max(1.0e-3, Lands - Lifted), 0.0, 1.0);
		Out.LeftSec = (Lands - Share01) * LengthSec; // A gait puts its own speed in
		Out.LeftCm = (Lands - Share01) * Spec.CycleCm;
		Out.StrideCm = Spec.CycleCm;
	}
}

// --- The clips together ----------------------------------------------------------------------------------------------

void FMurimResidentPlayer::Configure(const FMurimResidentRig& InRig, const UAnimSequence* Stance, double StanceSec)
{
	Rig = InRig;
	Clips.Reset();
	HeightScale = 1.0;
	Steps.Configure(Rig.GetShoe(0), Rig.GetShoe(1));
	FMurimResidentClipSpec Idle;
	Idle.bLoop = true;
	Idle.Plant[0].Add({0.0, 1.0});
	Idle.Plant[1].Add({0.0, 1.0});
	SetClip(Idle, Stance);
	Reset();
	Layers[0].Sec = StanceSec;
}

void FMurimResidentPlayer::SetClip(const FMurimResidentClipSpec& Spec, const UAnimSequence* Sequence)
{
	if (Sequence && Sequence->GetPlayLength() > UE_KINDA_SMALL_NUMBER)
	{
		FMurimResidentClip& Clip = Clips.FindOrAdd(Spec.Move);
		Clip = FMurimResidentClip{};
		Clip.Sequence = Sequence;
		Clip.Spec = Spec;
		Clip.LengthSec = Sequence->GetPlayLength();
	}
}

double FMurimResidentPlayer::LengthOf(EMurimResidentMove Move) const
{
	const FMurimResidentClip* Clip = Clips.Find(Move);
	return Clip ? Clip->LengthSec : 0.0;
}

const FMurimResidentClip* FMurimResidentPlayer::Tracked(EMurimResidentMove Move)
{
	FMurimResidentClip* Clip = Clips.Find(Move);
	if (Clip && Rig.IsReady())
	{
		Clip->Track(Rig);
	}
	return Clip;
}

/** The foot further back swings first, and the walk begins in the middle of the other one's plant. */
double FMurimResidentPlayer::PhaseToStart(const FMurimResidentClip& Gait) const
{
	const FVector Ahead = FRotator(0.0, WasYawDeg, 0.0).Vector();
	const FMurimResidentFootPose& Left = Steps.GetFoot(0);
	const FMurimResidentFootPose& Right = Steps.GetFoot(1);
	const bool bBothDown = Left.bPlanted == Right.bPlanted;
	const bool bLeftSwings = bBothDown ? ((Left.Print.PlaceCm - Right.Print.PlaceCm) | Ahead) < 0.0 : !Left.bPlanted;
	const FMurimResidentPlant& Stays = Gait.Spec.Plant[bLeftSwings ? 1 : 0][0];
	return FMath::Fmod(0.5 * (Stays.From01 + Stays.To01), 1.0);
}

void FMurimResidentPlayer::Play(EMurimResidentMove Move, double Sec)
{
	const FMurimResidentClip* Clip = Tracked(Move);
	if (!Clip)
	{
		return;
	}
	const EMurimResidentMove Before = GetMove();
	if (MurimResidentMoves::IsGait(Move) && !MurimResidentMoves::IsGait(Before))
	{
		Phase01 = PhaseToStart(*Clip);
	}
	FPlay Layer;
	Layer.Move = Move;
	Layer.Sec = Move == EMurimResidentMove::Idle && !Layers.IsEmpty() ? Layers[0].Sec : Sec;
	Layer.Blend01 = Layers.IsEmpty() ? 1.0 : 0.0;
	Layer.BlendSec = BlendFor(Before, Move);
	if (Layers.Num() >= MostLayers)
	{
		Layers.RemoveAt(0);
	}
	Layers.Add(Layer);
}

void FMurimResidentPlayer::Reset()
{
	const double Sec = Layers.IsEmpty() || Layers[0].Move != EMurimResidentMove::Idle ? 0.0 : Layers[0].Sec;
	Layers.Reset();
	Play(EMurimResidentMove::Idle, Sec);
	if (Layers.IsEmpty())
	{
		Layers.AddDefaulted();
	}
	SpeedCm = 0.0;
	SwayCm = SwayGoalCm = SwaySpeed = FVector::ZeroVector;
	bSeat = true;
}

bool FMurimResidentPlayer::SkipToEnd()
{
	if (Layers.IsEmpty() || MurimResidentMoves::IsLoop(GetMove()))
	{
		return false;
	}
	const double Length = LengthOf(GetMove());
	if (Length - Layers.Last().Sec < MostLagSec)
	{
		return false;
	}
	Layers.RemoveAt(0, Layers.Num() - 1);
	Layers[0].Sec = Length;
	Layers[0].Blend01 = 1.0;
	return true;
}

void FMurimResidentPlayer::KeepTime(double RuleSec, double DeltaSec)
{
	if (Layers.IsEmpty())
	{
		return;
	}
	FPlay& Top = Layers.Last();
	const double Due = Top.bFresh ? RuleSec : RuleSec - DeltaSec; // This frame's time is added in a moment
	if (MurimResidentMoves::IsLoop(Top.Move))
	{
		Top.Blend01 = Due > Top.BlendSec + MostLagSec ? 1.0 : Top.Blend01;
		return;
	}
	const double Sec = FMath::Clamp(Due, 0.0, LengthOf(Top.Move));
	if (FMath::Abs(Sec - Top.Sec) > MostLagSec)
	{
		Top.Blend01 = FMath::Min(1.0, Top.Blend01 + FMath::Abs(Sec - Top.Sec) / Top.BlendSec);
		Top.Sec = Sec;
	}
}

bool FMurimResidentPlayer::IsStanding() const
{
	return Layers.Num() == 1 && Layers[0].Move == EMurimResidentMove::Idle && SpeedCm == 0.0 &&
	       SwayCm.IsNearlyZero(0.1) && (bSeat || !Rig.IsReady() || Steps.IsSettled());
}

double FMurimResidentPlayer::ShareOf(const FPlay& Layer, const FMurimResidentClip& Clip) const
{
	const double Share = Clip.Spec.CycleCm > 0.0 ? Phase01 : (Clip.LengthSec > 0.0 ? Layer.Sec / Clip.LengthSec : 0.0);
	const bool bRises = Layer.Move == EMurimResidentMove::PutOn;
	if (!bWoodenCrate || (!bRises && Layer.Move != EMurimResidentMove::TakeOff))
	{
		return Share;
	}
	// Spend eleven of the 80 frames of the low crouch guiding the crate past the hip instead. Keep
	// the feet planted and the switch to the worn pack at 76%. The slowest part runs at half speed.
	const double Rise = bRises ? Share : 1.0 - Share;
	const double Frame = Rise * 80.0;
	const double Retimed =
	    Rise + 11.0 / 80.0 * (FMath::SmoothStep(19.0, 23.0, Frame) - FMath::SmoothStep(23.0, 56.0, Frame));
	return bRises ? Retimed : 1.0 - Retimed;
}

void FMurimResidentPlayer::AdvanceLayers(double DeltaSec)
{
	if (const FMurimResidentClip* Top = Clips.Find(GetMove()); Top && Top->Spec.CycleCm > 0.0)
	{
		Phase01 = FMath::Fmod(Phase01 + DeltaSec * SpeedCm / (Top->Spec.CycleCm * HeightScale), 1.0);
	}
	for (int32 Index = 0; Index < Layers.Num(); ++Index)
	{
		FPlay& Layer = Layers[Index];
		const double Length = LengthOf(Layer.Move);
		Layer.Sec += Layer.bFresh ? 0.0 : DeltaSec;
		Layer.bFresh = false;
		Layer.Sec = MurimResidentMoves::IsLoop(Layer.Move) && Length > 0.0 ? FMath::Fmod(Layer.Sec, Length)
		                                                                   : FMath::Min(Layer.Sec, Length);
		Layer.Blend01 = FMath::Min(1.0, Layer.Blend01 + DeltaSec / Layer.BlendSec);
	}
	while (Layers.Num() > 1 && Layers.Last().Blend01 >= 1.0)
	{
		Layers.RemoveAt(0);
	}
}

FVector FMurimResidentPlayer::SwayAfter(double Sec) const
{
	const double Rate = 2.0 / FMath::Max(0.02, SwaySec);
	const FVector Off = SwayCm - SwayGoalCm;
	return SwayGoalCm + (Off + (SwaySpeed + Off * Rate) * Sec) * FMath::Exp(-Rate * Sec);
}

/** A critically damped spring, exact for any length of frame. */
void FMurimResidentPlayer::AdvanceSway(double DeltaSec)
{
	const double Rate = 2.0 / FMath::Max(0.02, SwaySec);
	const double Fade = FMath::Exp(-Rate * DeltaSec);
	const FVector Push = SwaySpeed + (SwayCm - SwayGoalCm) * Rate;
	SwayCm = SwayAfter(DeltaSec);
	SwaySpeed = (SwaySpeed - Push * (Rate * DeltaSec)) * Fade;
	if (SwayGoalCm.IsZero() && SwayCm.IsNearlyZero(0.05) && SwaySpeed.IsNearlyZero(1.0))
	{
		SwayCm = SwaySpeed = FVector::ZeroVector;
	}
}

/** A session that begins anew or a test puts people somewhere else. No walker covers that in one frame. */
bool FMurimResidentPlayer::WasMoved(double DeltaSec, const FMurimResidentPlace& Place) const
{
	const double Yaw = FMath::Abs(FMath::FindDeltaAngleDegrees(WasYawDeg, Place.YawDeg));
	return FVector::Dist2D(Place.FeetCm, WasFeetCm) > FMath::Max(50.0, 250.0 * DeltaSec) || Yaw > 75.0 ||
	       FMath::Abs(Place.FeetCm.Z - WasFeetCm.Z) > 60.0;
}

void FMurimResidentPlayer::ReadBody(double DeltaSec, const FMurimResidentPlace& Place, FMurimResidentStepInput& Out)
{
	const bool bGait = MurimResidentMoves::IsGait(GetMove());
	Out.DeltaSec = DeltaSec;
	Out.BodyCm = Place.FeetCm + SwayCm;
	Out.BodyYawDeg = Place.YawDeg;
	Out.bGait = bGait;
	Out.StepSec = Place.StepSec;
	Out.StopInCm = Place.StopInCm;
	if (DeltaSec > 0.0 && !bSeat)
	{
		FVector Way = (Place.FeetCm - WasFeetCm) / DeltaSec;
		Way.Z = 0.0;
		// A gait goes where the route goes. The body coming back over its feet is told apart, see DriftCm.
		Out.VelocityCmPerSec = bGait ? Way : Way + FVector(SwaySpeed.X, SwaySpeed.Y, 0.0);
		const double Rate = FMath::FindDeltaAngleDegrees(WasYawDeg, Place.YawDeg) / DeltaSec;
		YawRate = Rate == 0.0 ? 0.0 : FMath::Lerp(YawRate, Rate, DeltaSec / (DeltaSec + 0.04));
	}
	Out.YawRateDegPerSec = YawRate;
	Out.YawLeftDeg = Place.YawLeftDeg != 0.0 ? Place.YawLeftDeg : UsualTurnLeftDeg * FMath::Sign(YawRate);
	WasFeetCm = Place.FeetCm;
	WasYawDeg = Place.YawDeg;
}

/** 0 on the feet, 1 on the seat or the bed. */
double FMurimResidentPlayer::SeatShare(double HipHeightCm)
{
	const FMurimResidentClip* Sit =
	    Tracked(Has(EMurimResidentMove::Sit) ? EMurimResidentMove::Sit : EMurimResidentMove::SitBare);
	const FMurimResidentClip* Idle = Tracked(EMurimResidentMove::Idle);
	if (!Sit || !Idle)
	{
		return 0.0;
	}
	const double High = Idle->At(0, 0.0).HipCm.Z;
	const double Low = Sit->At(0, 0.0).HipCm.Z;
	return High - Low > 5.0 ? FMath::SmoothStep(0.0, 1.0, (High - HipHeightCm) / (High - Low)) : 0.0;
}

void FMurimResidentPlayer::AskFeet(const FMurimResidentPlace& Place, FMurimResidentStepInput& Out)
{
	const FMurimResidentClip* Top = Tracked(GetMove());
	const FMurimResidentClip* Idle = Tracked(EMurimResidentMove::Idle);
	if (!Top || !Idle)
	{
		return;
	}
	const double Share = ShareOf(Layers.Last(), *Top);
	double Height = 0.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FMurimResidentFootAsk& Ask = Out.Feet[Side];
		Top->Ask(Side, Share, Ask);
		Ask.Rest = Idle->At(Side, 0.0).Sole.Print;
		// Clip distances are at the original height. The route, sway and ground are already in world centimetres.
		Ask.Now.PlaceCm *= HeightScale;
		Ask.Rest.PlaceCm *= HeightScale;
		Ask.Landing.PlaceCm *= HeightScale;
		Ask.LiftCm *= HeightScale;
		Ask.LeftCm *= HeightScale;
		Ask.StrideCm *= HeightScale;
		if (Top->Spec.CycleCm > 0.0 && !Ask.bPlanted)
		{
			Ask.LeftSec = Ask.LeftCm / FMath::Max(20.0, SpeedCm);
			Ask.DriftCm = SwayAfter(Ask.LeftSec) - SwayCm;
		}
		for (int32 Index = 0; Index < Layers.Num(); ++Index)
		{
			if (const FMurimResidentClip* Clip = Tracked(Layers[Index].Move))
			{
				const FVector Hip = Clip->At(Side, ShareOf(Layers[Index], *Clip)).HipCm;
				const double Weight = Index == 0 ? 1.0 : FMath::SmoothStep(0.0, 1.0, Layers[Index].Blend01);
				Ask.HipCm = FMath::Lerp(Ask.HipCm, Hip, Weight);
			}
		}
		Height += 0.5 * Ask.HipCm.Z; // SeatShare compares heights in the original clips
		Ask.HipCm *= HeightScale;
	}
	const auto Move = GetMove();
	if (Move == EMurimResidentMove::SitDownBare || Move == EMurimResidentMove::StandUpBare)
	{
		Outcome.AtStool = SeatShare(Height);
	}
	SeatLiftNow = Place.SeatLiftCm == 0.0 ? 0.0 : Place.SeatLiftCm * SeatShare(Height);
	Out.Feet[0].HipCm.Z += SeatLiftNow;
	Out.Feet[1].HipCm.Z += SeatLiftNow;
}

void FMurimResidentPlayer::SampleLayers()
{
	Outcome.Layers.Reset();
	Outcome.PackPhase = -1.0;
	Outcome.AtStool = 0.0;
	for (int32 Index = 0; Index < Layers.Num(); ++Index)
	{
		const FPlay& Layer = Layers[Index];
		const FMurimResidentClip* Clip = Clips.Find(Layer.Move);
		if (!Clip)
		{
			continue;
		}
		const double Weight = Index == 0 ? 1.0 : FMath::SmoothStep(0.0, 1.0, Layer.Blend01);
		const double Share = ShareOf(Layer, *Clip);
		Outcome.Layers.Add({Clip->Sequence, Share * Clip->LengthSec, Weight});
		// Only the seated layer has an empty hand on the lap. Fade that adjustment with the layer.
		const double Sitting = Layer.Move == EMurimResidentMove::SitBare ? 1.0 : 0.0;
		Outcome.AtStool = FMath::Lerp(Outcome.AtStool, Sitting, Weight);
		if (bWoodenCrate && Index == Layers.Num() - 1 &&
		    (Layer.Move == EMurimResidentMove::PutOn || Layer.Move == EMurimResidentMove::TakeOff))
		{
			Outcome.PackPhase = Layer.Move == EMurimResidentMove::PutOn ? Share : 1.0 - Share;
		}
	}
}

void FMurimResidentPlayer::Update(double DeltaSec, const FMurimResidentPlace& Place, const IMurimResidentGround& Ground)
{
	if (HeightScale != Place.HeightScale)
	{
		HeightScale = Place.HeightScale;
		const auto ScaledShoe = [this](int32 Side)
		{
			FMurimResidentShoe Shoe = Rig.GetShoe(Side);
			Shoe.HeelBackCm *= HeightScale;
			Shoe.BallAheadCm *= HeightScale;
			Shoe.BackCm *= HeightScale;
			Shoe.HeelAsideCm *= HeightScale;
			Shoe.BallAsideCm *= HeightScale;
			Shoe.ToeAheadCm *= HeightScale;
			Shoe.AnkleUpCm *= HeightScale;
			Shoe.BallUpCm *= HeightScale;
			Shoe.RadiusCm *= HeightScale;
			Shoe.LegCm *= HeightScale;
			return Shoe;
		};
		Steps.Configure(ScaledShoe(0), ScaledShoe(1));
		bSeat = true; // Replant under the resized stance without restarting any clip
	}
	bSeat |= WasMoved(DeltaSec, Place);
	AdvanceLayers(DeltaSec);
	AdvanceSway(DeltaSec);
	SampleLayers();
	Outcome.bFeet = Rig.IsReady() && Clips.Contains(EMurimResidentMove::Idle);
	if (!Outcome.bFeet)
	{
		return;
	}
	FMurimResidentStepInput Input;
	ReadBody(DeltaSec, Place, Input);
	AskFeet(Place, Input);
	if (bSeat)
	{
		Steps.Seat(Input, Ground);
		YawRate = 0.0;
		bSeat = false;
	}
	else
	{
		Steps.Step(Input, Ground);
	}
	Outcome.Feet[0] = Steps.GetFoot(0);
	Outcome.Feet[1] = Steps.GetFoot(1);
	Outcome.ShiftCm = SwayCm + Steps.GetBodyShiftCm() + FVector(0.0, 0.0, SeatLiftNow);
}
