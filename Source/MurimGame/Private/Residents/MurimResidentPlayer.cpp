#include "Residents/MurimResidentPlayer.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "MurimResidentLaneModel.h"
#include "Residents/MurimResidentAnimInstance.h"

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

/** Hold the silk sleeve clear of the rail through the sit, turn and rise. */
void BlendSilk(FMurimResidentPlayer::FOutcome& Body, EMurimResidentMove Move, double Clip, double Turn, double Weight)
{
	double Cuff = 0.0;
	FVector2D Drape = FVector2D::ZeroVector;
	if (Move == EMurimResidentMove::SitDownBare)
	{
		Cuff = FMath::SmoothStep(0.39, 0.67, Clip);
	}
	else if (Move == EMurimResidentMove::StandUpBare)
	{
		Cuff = 1.0 - FMath::SmoothStep(0.33, 0.61, Clip);
	}
	else if (Move == EMurimResidentMove::SitBare)
	{
		Cuff = 1.0;
	}
	else if (Move == EMurimResidentMove::GetUp || Move == EMurimResidentMove::LieDown)
	{
		Cuff = 1.0 - FMath::SmoothStep(0.08, 0.23, Turn);
		// The skirt has separate cloth tracks in each direction. Leave room over
		// the right knee and shin when they pass under the outer folds.
		if (Move == EMurimResidentMove::GetUp)
		{
			Drape =
			    FVector2D(2.8, 3.4) * FMath::SmoothStep(0.33, 0.43, Turn) * (1.0 - FMath::SmoothStep(0.56, 0.69, Turn));
		}
		else
		{
			Drape = FVector2D(1.3, 0.85) * FMath::SmoothStep(0.48, 0.56, Turn) *
			        (1.0 - FMath::SmoothStep(0.59, 0.71, Turn));
		}
	}
	Body.GatherCuff = FMath::Lerp(Body.GatherCuff, Cuff, Weight);
	Body.DrapeCm = FMath::Lerp(Body.DrapeCm, Drape, Weight);
}

void BlendBedTurn(FMurimResidentPlayer::FOutcome& Body, EMurimResidentMove Move, double Share, double Weight)
{
	const double Clip = Share;
	if (Move == EMurimResidentMove::GetUp)
	{
		// GetUp retraces the LieDown keys with a quicker turn in the middle (moves.py).
		const double Ease = Share * Share * Share * (10.0 + Share * (6.0 * Share - 15.0));
		Share = 1.0 - 0.35 * Ease - 0.65 * Share;
	}
	else if (Move != EMurimResidentMove::LieDown)
	{
		Share = Move == EMurimResidentMove::Sleep ? 1.0 : 0.0;
	}
	// Reach out before the near knee comes up. Jin has to clear the hem of her robe.
	double Brace;
	if (Body.Fit == EMurimResidentFit::Crate)
	{
		const double Release = FMath::SmoothStep(0.70, 0.86, Share);
		Brace = FMath::SmoothStep(0.08, 0.22, Share) * (1.0 - Release);
		// As the porter leans back the hand rolls from the fingertips onto the palm.
		const double Roll =
		    -0.45 * (1.0 - FMath::SmoothStep(0.21, 0.34, Share)) + 2.72 * FMath::SmoothStep(0.55, 0.69, Share);
		// Arc four centimetres over the jacket on release.
		Body.PalmLiftCm = FMath::Lerp(Body.PalmLiftCm, Brace * (Roll + 16.0 * Release), Weight);
		Body.OnBolster = FMath::Lerp(Body.OnBolster, FMath::SmoothStep(0.76, 0.91, Share), Weight);
	}
	else if (Body.Fit == EMurimResidentFit::Silk)
	{
		BlendSilk(Body, Move, Clip, Share, Weight);
		Brace = FMath::SmoothStep(0.115, 0.24, Share) * (1.0 - FMath::SmoothStep(0.59, 0.80, Share));
		// Arc six centimetres over the hem, then skim the folds at the waist.
		const double Folds = FMath::SmoothStep(0.755, 0.834, Share) * (1.0 - FMath::SmoothStep(0.84, 0.92, Share));
		Body.PalmLiftCm = FMath::Lerp(Body.PalmLiftCm, 24.0 * Brace * (1.0 - Brace) + 0.8 * Folds, Weight);
	}
	else
	{
		Brace = FMath::SmoothStep(0.20, 0.38, Share) * (1.0 - FMath::SmoothStep(0.62, 0.81, Share));
	}
	Body.OnQuilt = FMath::Lerp(Body.OnQuilt, Brace, Weight);
	// Draw each heel in until it passes the bed rail. The left leg leads onto
	// these four beds by a twentieth of the turn, and follows on the way out.
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const double T = Share - Side * 0.05;
		const double Draw = FMath::SmoothStep(0.12, 0.33, T) * (1.0 - FMath::SmoothStep(0.34, 0.55, T));
		Body.Tuck[Side] = FMath::Lerp(Body.Tuck[Side], Draw, Weight);
		if (Body.Fit == EMurimResidentFit::Silk)
		{
			// Let each foot fall as it clears the hem. Otherwise both sweep round at hip height.
			const double Swing = FMath::SmoothStep(0.11, 0.22, T) * (1.0 - FMath::SmoothStep(0.22, 0.42, T));
			// On the pad the robe props up her calves. Rest both heels on the linen.
			const double Rest = FMath::SmoothStep(0.56, 0.75, Share);
			Body.LowerHeelCm[Side] = FMath::Lerp(Body.LowerHeelCm[Side], 16.0 * Swing + 2.65 * Rest, Weight);
		}
	}
}

// Turn the strand first one way and then the other as the left fingers test it.
double TiltThread(double Share)
{
	return -13.0 * FMath::SmoothStep(0.04, 0.25, Share) + 30.0 * FMath::SmoothStep(0.25, 0.51, Share) -
	       26.0 * FMath::SmoothStep(0.51, 0.76, Share) + 9.0 * FMath::SmoothStep(0.76, 0.96, Share);
}

void BlendThread(FMurimResidentPlayer::FOutcome& Body, EMurimResidentMove Move, double Share, double Weight)
{
	// Carry the thread below the working height. Let the hands counter the
	// weight shift together so that the two ends stay in the fingers.
	const bool bCarry = Move == EMurimResidentMove::Walk || Move == EMurimResidentMove::Snow;
	const double Rock = bCarry ? 4.5 * FMath::Sin(Share * 2.0 * UE_DOUBLE_PI) : 0.0;
	const double Tilt = Move == EMurimResidentMove::Work ? TiltThread(Share) : Rock;
	Body.ThreadTiltDeg = FMath::Lerp(Body.ThreadTiltDeg, Tilt, Weight);
	Body.ThreadDropCm = FMath::Lerp(Body.ThreadDropCm, bCarry ? 4.0 : 0.0, Weight);
}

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

/** The foot further back swings first. Start a little earlier in the plant to give that foot time to rise. */
double FMurimResidentPlayer::PhaseToStart(const FMurimResidentClip& Gait) const
{
	const FVector Ahead = FRotator(0.0, WasYawDeg, 0.0).Vector();
	const FMurimResidentFootPose& Left = Steps.GetFoot(0);
	const FMurimResidentFootPose& Right = Steps.GetFoot(1);
	const bool bBothDown = Left.bPlanted == Right.bPlanted;
	const bool bLeftSwings = bBothDown ? ((Left.Print.PlaceCm - Right.Print.PlaceCm) | Ahead) < 0.0 : !Left.bPlanted;
	const int32 Side = bLeftSwings ? 1 : 0;
	const FMurimResidentPlant& Stays = Gait.Spec.Plant[Side][0];
	// After a turn the planted shoe can already be a long way behind the hips.
	// Give it an earlier lift instead of stretching that leg to the end of a full step.
	const double Behind = (WasFeetCm + SwayCm - Steps.GetFoot(Side).Print.PlaceCm) | Ahead;
	const double Start = LaneSeed.IsSet() ? 0.43 + 0.2 * FMath::SmoothStep(5.0, 21.0, Behind) : 0.5;
	return FMath::Fmod(FMath::Lerp(Stays.From01, Stays.To01, Start), 1.0);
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
	if (LaneSeed.IsSet())
	{
		PrepareLaneLayer(Layer, Before);
	}
	if (Layers.Num() >= MostLayers)
	{
		Layers.RemoveAt(0);
	}
	Layers.Add(Layer);
}

void FMurimResidentPlayer::PrepareLaneLayer(FPlay& Layer, EMurimResidentMove Before) const
{
	using EMove = EMurimResidentMove;
	const EMove Move = Layer.Move;
	if (Move == EMove::Work || Move == EMove::Sweep || Move == EMove::Eat || Move == EMove::Sleep ||
	    Move == EMove::SitBare || Move == EMove::Rest || Move == EMove::Idle)
	{
		Layer.Rhythm = LaneSeed;
	}
	if (!Layers.IsEmpty())
	{
		Layer.GripSec = Move == EMove::Eat ? MealGripSec : Move == EMove::Sweep ? BroomGripSec : 0.0;
	}
	if (Before == EMove::DoorPull || Before == EMove::DoorPush)
	{
		Layer.BlendSec = 0.30; // Let the shoulder finish bringing the arm in as the feet set off.
	}
}

void FMurimResidentPlayer::SetHandoffTime(double SecondsFromEdge)
{
	if (!Layers.IsEmpty())
	{
		Layers.Last().EdgeSec = SecondsFromEdge;
	}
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
	WantedStride = Stride = 1.0;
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
	if (Layer.Sample01 >= 0.0)
	{
		return Layer.Sample01;
	}
	const double Share = Clip.Spec.CycleCm > 0.0 ? Phase01 : (Clip.LengthSec > 0.0 ? Layer.Sec / Clip.LengthSec : 0.0);
	if (LaneSeed.IsSet() && (Layer.Move == EMurimResidentMove::DoorPull || Layer.Move == EMurimResidentMove::DoorPush))
	{
		// Follow through as the leaf moves so the elbow can relax after release.
		return Share + 0.10 * (FMath::SmoothStep(0.34, 0.60, Share) - FMath::SmoothStep(0.60, 1.0, Share));
	}
	const bool bRises = Layer.Move == EMurimResidentMove::PutOn;
	if (!bRises && Layer.Move != EMurimResidentMove::TakeOff)
	{
		return Share;
	}
	if (Outcome.Fit != EMurimResidentFit::Crate)
	{
		if (!LaneSeed.IsSet() ||
		    Clip.Spec.Carry[static_cast<int32>(EMurimResidentCarrier::Back)] != EMurimResidentThing::None)
		{
			return Share;
		}
		// Settle a handheld tool into the fingers. Keep the authored instant of transfer
		// and the timing at both ends, with a lower speed through the handover itself.
		const double Cut = bRises ? Clip.Spec.Aside.To01 : Clip.Spec.Aside.From01;
		const double Distance = Share - Cut;
		const double Near = FMath::Max(0.0, 1.0 - FMath::Square(Distance / 0.16));
		return Share - 0.42 * Distance * Near * Near;
	}
	// Ease through the crouch and give the weight time to round the hip. Match the authored
	// timing again before the harness takes the load at 76%, in both directions.
	const double Rise = bRises ? Share : 1.0 - Share;
	const double Frame = Rise * 80.0;
	const double Retimed =
	    Rise + 10.0 / 80.0 * (FMath::SmoothStep(16.0, 25.0, Frame) - FMath::SmoothStep(25.0, 56.0, Frame));
	return bRises ? Retimed : 1.0 - Retimed;
}

void FMurimResidentPlayer::FPlay::AdvanceCycle(double Length)
{
	Cycle += static_cast<uint64>(Sec / Length);
	Sec = FMath::Fmod(Sec, Length);
	if (!Rhythm.IsSet())
	{
		return;
	}
	const auto Stroke = MurimResidentLane::Stroke(Rhythm.GetValue(), Cycle, Sec / Length);
	Sample01 = Stroke.Phase01;
	if (Move == EMurimResidentMove::Work)
	{
		TurnDeg = Stroke.TurnDeg;
	}
	else if (GripSec > 0.0)
	{
		// While taking or putting things back, both hands have to go to a fixed point.
		const double Free = FMath::SmoothStep(1.0, 1.5, EdgeSec);
		TurnDeg = Stroke.TurnDeg * Free * (Move == EMurimResidentMove::Eat ? 0.5 : 1.0);
	}
}

void FMurimResidentPlayer::AdvanceGait(double DeltaSec)
{
	if (const FMurimResidentClip* Top = Clips.Find(GetMove()); Top && Top->Spec.CycleCm > 0.0)
	{
		// On stairs shorten the stride with the pace so the trailing foot need not
		// cross two risers to catch up. Ease both the phase and the predicted landing.
		const double Cycle = Top->Spec.CycleCm * HeightScale;
		if (LaneSeed.IsSet())
		{
			// Sit into a step before the lower shoe lands. Allow for a kerb even on
			// a route that takes a full stride. The outgoing layer keeps its last bend.
			const double Rise = FMath::Abs(Steps.GetFoot(0).Print.PlaceCm.Z - Steps.GetFoot(1).Print.PlaceCm.Z);
			const double Level =
			    FMath::SmoothStep(0.65, 1.0, WantedStride) * (1.0 - FMath::SmoothStep(3.0, 10.0, Rise));
			double& Amount = Layers.Last().LevelStride;
			Amount = FMath::FInterpConstantTo(Amount, Level, DeltaSec, Level < Amount ? 5.0 : 2.5);
		}
		// Take small steps during a tight walking turn. With a full stride the hips
		// can turn over a slow plant until the legs are crossed for almost a second.
		const double Turn = LaneSeed.IsSet() ? FMath::Abs(YawRate) / 145.0 : 0.0;
		const double Around = Turn > 0.0 ? FMath::Clamp(SpeedCm / (Turn * Cycle), 0.22, 1.0) : 1.0;
		Stride = FMath::FInterpConstantTo(Stride, FMath::Min(WantedStride, Around), DeltaSec,
		                                  Around < WantedStride ? 5.0 : 2.4);
		Stride = FMath::Max(Stride, FMath::Min(1.0, SpeedCm / (MostCyclesPerSec * Cycle)));
		Phase01 = FMath::Fmod(Phase01 + DeltaSec * SpeedCm / (Cycle * Stride), 1.0);
	}
	else
	{
		Stride = 1.0;
	}
}

void FMurimResidentPlayer::AdvanceLayers(double DeltaSec)
{
	AdvanceGait(DeltaSec);
	for (int32 Index = 0; Index < Layers.Num(); ++Index)
	{
		FPlay& Layer = Layers[Index];
		const double Length = LengthOf(Layer.Move);
		Layer.Sec += Layer.bFresh ? 0.0 : DeltaSec;
		Layer.bFresh = false;
		if (MurimResidentMoves::IsLoop(Layer.Move) && Length > 0.0)
		{
			Layer.AdvanceCycle(Length);
		}
		else
		{
			Layer.Sec = FMath::Min(Layer.Sec, Length);
		}
		Layer.Blend01 = Layer.GripSec > 0.0 ? FMath::Clamp(Layer.EdgeSec / Layer.GripSec, 0.0, 1.0)
		                                    : FMath::Min(1.0, Layer.Blend01 + DeltaSec / Layer.BlendSec);
	}
	// Keep the empty-handed pose underneath while the hands are occupied. It comes back
	// as they let go. The proxy need only sample it while the upper layer is fading.
	const int32 Keep = !Layers.IsEmpty() && Layers.Last().GripSec > 0.0 ? 2 : 1;
	while (Layers.Num() > Keep && Layers.Last().Blend01 >= 1.0)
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
	Out.bLane = LaneSeed.IsSet();
	Out.StepSec = Place.StepSec;
	Out.StopInCm = Place.StopInCm;
	if (Out.bLane && (GetMove() == EMurimResidentMove::DoorPull || GetMove() == EMurimResidentMove::DoorPush))
	{
		Out.SwayStepCm = SwayAfter(0.8 * Place.StepSec) - SwayCm;
	}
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
		Ask.LeftCm *= HeightScale * Stride;
		Ask.StrideCm *= HeightScale * Stride;
		Ask.Landing.PlaceCm.X = FMath::Lerp(Ask.Rest.PlaceCm.X, Ask.Landing.PlaceCm.X, Stride);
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
	if (Outcome.AtStool > 0.0)
	{
		Outcome.AtStool *= SeatShare(Height);
	}
	// Give the step solver the same lift as the pose. A long reach or a lower tread can take it back.
	HipLiftCm += Place.SeatLiftCm == 0.0 ? 0.0 : Place.SeatLiftCm * SeatShare(Height);
	Out.Feet[0].HipCm.Z += HipLiftCm;
	Out.Feet[1].HipCm.Z += HipLiftCm;
}

bool FMurimResidentPlayer::WatchesHands() const
{
	const bool bCloseWork = Outcome.Fit == EMurimResidentFit::Pot || Outcome.Fit == EMurimResidentFit::Thread;
	return bCloseWork && LaneSeed.IsSet() && GetMove() == EMurimResidentMove::Work;
}

void FMurimResidentPlayer::SampleHandover(EMurimResidentMove Move, const FMurimResidentClip& Clip, double Share)
{
	const bool bRising = Move == EMurimResidentMove::PutOn;
	if (!bRising && Move != EMurimResidentMove::TakeOff)
	{
		return;
	}
	const double Rise = bRising ? Share : 1.0 - Share;
	if (Outcome.Fit == EMurimResidentFit::Crate)
	{
		Outcome.PackPhase = Rise;
		return;
	}
	const auto& Aside = Clip.Spec.Aside;
	const double Cut = bRising ? Aside.To01 : 1.0 - Aside.From01;
	const double LeftSec = (Cut - Rise) * Clip.LengthSec;
	Outcome.HandOver = 1.0 - FMath::SmoothStep(0.06, 0.46, LeftSec);
	Outcome.LookAhead = 1.0 - FMath::SmoothStep(0.0, 0.30, FMath::Min(Share, 1.0 - Share) * Clip.LengthSec);
}

void FMurimResidentPlayer::SampleLayers()
{
	HipLiftCm = 0.0;
	Outcome.Layers.Reset();
	Outcome.PackPhase = -1.0;
	Outcome.HandOver = 0.0;
	Outcome.LookAhead = 1.0;
	Outcome.WorkTurnDeg = 0.0;
	Outcome.AtStool = 0.0;
	Outcome.OnQuilt = 0.0;
	Outcome.PalmLiftCm = 0.0;
	Outcome.GatherCuff = 0.0;
	Outcome.DrapeCm = FVector2D::ZeroVector;
	Outcome.LowerHeelCm[0] = Outcome.LowerHeelCm[1] = 0.0;
	Outcome.OnBolster = 0.0;
	Outcome.ThreadTiltDeg = 0.0;
	Outcome.ThreadDropCm = 0.0;
	Outcome.Tuck[0] = Outcome.Tuck[1] = 0.0;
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
		Outcome.WorkTurnDeg = FMath::Lerp(Outcome.WorkTurnDeg, Layer.TurnDeg, Weight);
		// All three share the same hand on the lap at the join. Fade it with the hips and the meal layer.
		const bool bLap = Layer.Move == EMurimResidentMove::SitBare || Layer.Move == EMurimResidentMove::SitDownBare ||
		                  Layer.Move == EMurimResidentMove::StandUpBare;
		const double Sitting = bLap ? 1.0 : 0.0;
		Outcome.AtStool = FMath::Lerp(Outcome.AtStool, Sitting, Weight);
		if (LaneSeed.IsSet())
		{
			// Ease out of the crouch as the supporting leg takes the weight. Preserve the low
			// walk on snow and the frail gait. The loaded walk starts with a deeper bend.
			const bool bWalk = Layer.Move == EMurimResidentMove::Walk || Layer.Move == EMurimResidentMove::WalkBare;
			const double Rise = Layer.Move == EMurimResidentMove::Loaded ? 0.047 : bWalk ? 0.026 : 0.0;
			HipLiftCm = FMath::Lerp(HipLiftCm, Rise * Layer.LevelStride * Rig.GetShoe(0).LegCm * HeightScale, Weight);
			BlendBedTurn(Outcome, Layer.Move, Share, Weight);
			if (Outcome.Fit == EMurimResidentFit::Thread)
			{
				BlendThread(Outcome, Layer.Move, Share, Weight);
			}
			if (Index == Layers.Num() - 1)
			{
				SampleHandover(Layer.Move, *Clip, Share);
			}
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
	Outcome.ShiftCm = SwayCm + Steps.GetBodyShiftCm() + FVector(0.0, 0.0, HipLiftCm);
}
