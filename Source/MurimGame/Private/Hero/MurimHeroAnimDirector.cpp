#include "Hero/MurimHeroAnimDirector.h"

namespace
{
constexpr double GQuickHalfLifeSec = 0.035; // Answers that must read within two frames
constexpr double GStartHalfLifeSec = 0.045;
constexpr double GStrideHalfLifeSec = 0.07;
constexpr double GRestHalfLifeSec = 0.12;
constexpr double GMinShiftWaitSec = 9.0;
constexpr double GMaxShiftWaitSec = 17.0;
constexpr double GRunLandingSpeed = 80.0; // Slower landings play the clip, faster ones keep the stride
constexpr double GLandSinkCm = 9.0;
constexpr double GSoftDropCm = 12.0; // A landing from this height hardly bends the knees
constexpr double GJumpDropCm = 55.0; // And from the height of a jump they bend all the way
constexpr double GGravityCmPerSec2 = 980.0;
constexpr double GLeastLanding = 0.15;
constexpr double GTurnClipMinDeg = 60.0;
constexpr double GRestAimSec = 0.3;
constexpr double GSetOffStride = 0.24;
constexpr double GMaxTrimShare = 0.02;   // Of the step rate, well inside the baseline's 5%
constexpr double GEarlyTrimShare = 0.12; // While she is still getting into the gait
constexpr double GEarlyTrimSec = 1.0;
constexpr double GRunJumpSpeed = 20.0;    // From a stand both toes push until 0.13 s. Faster, they would slide
constexpr double GStopRiseFromSec = 0.26; // The weight is caught by now. From here the stop clips play faster
constexpr double GJogStopHurry = 1.7;
constexpr double GSprintStopHurry = 1.5;
constexpr double GFallStretchedSec = 0.336;
constexpr double GFallLifeFromSec = 0.45;
constexpr double GFallLifeInSec = 0.6;
constexpr double GSlowPivotSpeed = 120.0; // A pivot from less than this drives off like a start
constexpr double GStopClipSpeed = 220.0;  // A walk stops within its own step
constexpr double GFastStopSpeed = 480.0;
constexpr double GContactSlack = 1.02; // Steady gaits end a contact by the stride, never by the distance
constexpr double GRestStaySec = 1.0;
constexpr double GShortestStandSec = 0.14;
constexpr double GSkippedArcCm = 9.0;

EMurimHeroClip LoopFor(EMurimHeroGait Gait)
{
	switch (Gait)
	{
	case EMurimHeroGait::Sprint:
		return EMurimHeroClip::Sprint;
	case EMurimHeroGait::Jog:
		return EMurimHeroClip::Jog;
	default:
		return EMurimHeroClip::Walk;
	}
}

EMurimHeroClip StairFor(EMurimHeroGait Gait, bool bUp)
{
	switch (Gait)
	{
	case EMurimHeroGait::Sprint:
		return bUp ? EMurimHeroClip::StairUpSprint : EMurimHeroClip::StairDownSprint;
	case EMurimHeroGait::Jog:
		return bUp ? EMurimHeroClip::StairUpJog : EMurimHeroClip::StairDownJog;
	default:
		return bUp ? EMurimHeroClip::StairUpWalk : EMurimHeroClip::StairDownWalk;
	}
}

/** The curve value at a share of the swing. */
double ReadCurve(const TStaticArray<double, FMurimHeroStep::Points>& Curve, double Alpha)
{
	const double At = FMath::Clamp(Alpha, 0.0, 1.0) * (FMurimHeroStep::Points - 1);
	const int32 Low = FMath::Min(FMath::FloorToInt32(At), FMurimHeroStep::Points - 2);
	return FMath::Lerp(Curve[Low], Curve[Low + 1], At - Low);
}

/** How far a phase lies past a mark, 0 to 1. */
double PhaseSince(double Phase, double Mark)
{
	const double Past = FMath::Frac(Phase - Mark);
	return Past >= 1.0 ? 0.0 : Past;
}

FClipSpan SpanAt(const TArray<FMurimHeroWindow>& Windows, double Time01)
{
	FClipSpan Span;
	for (const FMurimHeroWindow& Window : Windows)
	{
		if (Time01 >= Window.Start && Time01 <= Window.End)
		{
			return FClipSpan{true, Window.Start, Window.End};
		}
		if (Window.End < Time01)
		{
			Span.Start = FMath::Max(Span.Start, Window.End);
		}
		else if (Window.Start > Time01)
		{
			Span.End = FMath::Min(Span.End, Window.Start);
		}
	}
	return Span;
}
} // namespace

void FMurimHeroScore::Add(EMurimHeroClip Clip, double Time01, double EarlierTime01, double Weight)
{
	if (SampleCount < MaxSamples && Weight > 1.0e-3)
	{
		Samples[SampleCount++] = FMurimHeroSample{Clip, Time01, EarlierTime01, Weight};
	}
}

void FMurimHeroAnimDirector::Reset()
{
	*this = FMurimHeroAnimDirector{};
	NextShiftSec = Random.FRandRange(GMinShiftWaitSec, GMaxShiftWaitSec);
}

void FMurimHeroAnimDirector::SetSource(ESource NewSource, EMurimHeroClip NewLead, double HalfLifeSec)
{
	if (NewSource == Source && NewLead == Lead)
	{
		return;
	}
	Score.bNewSource = Source != ESource::None;
	Score.BlendHalfLifeSec = HalfLifeSec;
	Source = NewSource;
	Lead = NewLead;
	SourceSec = 0.0;
}

const FMurimHeroScore& FMurimHeroAnimDirector::Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
                                                    double Dt, bool bHop)
{
	bHopping = bHop || (bHopping && Motion.Phase >= EMurimHeroPhase::Rise);
	if (NextShiftSec <= 0.0)
	{
		Reset();
	}
	if (!bHasLast)
	{
		LastStride01 = StrideOf(Motion);
		LastFacingDeg = StillFacingDeg = Motion.FacingYawDeg;
		bHasLast = true;
	}
	Score.SampleCount = 0;
	Score.bNewSource = false;
	Score.SinkCm = 0.0;
	Score.FallLife = 0.0;
	Score.bStanding = Motion.Phase == EMurimHeroPhase::Idle;
	Score.LeadShare = 1.0;
	bWasByStride = bByStride;
	bByStride = false;
	LastSourceSec = SourceSec;
	SourceSec += Dt * StopPace();
	StepSec = Dt;
	StepCm = Motion.SpeedCmPerSec * Dt;
	FadeTrim(Motion, Dt);
	Choose(Clips, Motion, Dt);
	if (bByStride)
	{
		PlanByStride(Clips, Motion);
	}
	else
	{
		PlanByClip(Clips, Dt);
	}
	LastStride01 = StrideOf(Motion);
	LastFacingDeg = Motion.FacingYawDeg;
	return Score;
}

double FMurimHeroAnimDirector::StrideOf(const FMurimHeroMotion& Motion) const
{
	return FMath::Frac(Motion.Stride01 + (bSwapFeet ? 0.5 : 0.0) + StrideTrim);
}

void FMurimHeroAnimDirector::FadeTrim(const FMurimHeroMotion& Motion, double Dt)
{
	TrimSec = StrideTrim == 0.0 ? 0.0 : TrimSec + Dt;
	const double Share = TrimSec < GEarlyTrimSec ? GEarlyTrimShare : GMaxTrimShare;
	const double Most = FMath::Max(Motion.StepsPerSec * 0.5, 0.3) * Share * Dt;
	StrideTrim -= FMath::Clamp(StrideTrim, -Most, Most);
}

/** Where in the stride of the loops a start or a pivot is by now. */
double FMurimHeroAnimDirector::PhaseOfClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion) const
{
	const FMurimHeroClipFact& Fact = Clips.Fact(Lead);
	const double StridesPerSec = FMath::Max(Motion.StepsPerSec * 0.5, 0.6);
	const double Time01 = FMath::Clamp(SourceSec / Fact.DurationSec, 0.0, 1.0);
	// These clips end in the loop with the left foot striking. PivotR ends on the right.
	double Beat = Lead == EMurimHeroClip::PivotR ? 0.5 : 0.0;
	double Left = FMath::Max(0.0, Fact.DurationSec - SourceSec);
	// Left early, as at a flight, it is still in steps of its own. Then the strike nearest to now says where it is.
	for (int32 Side = 0; Side < 2 && Source == ESource::Start && Motion.bStairs; ++Side)
	{
		const FClipSpan Span = SpanAt(Fact.Planted[Side], Time01);
		const bool bKnown = Span.bPlanted ? Span.Start > 0.0 : Span.End < 1.0;
		const double StrikeSec = ((Span.bPlanted ? Span.Start : Span.End) - Time01) * Fact.DurationSec;
		if (bKnown && FMath::Abs(StrikeSec) < FMath::Abs(Left))
		{
			Beat = Side == 0 ? 0.0 : 0.5;
			Left = StrikeSec;
		}
	}
	return Beat - Left * StridesPerSec;
}

void FMurimHeroAnimDirector::HandOver(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion)
{
	if ((Source != ESource::Start && Source != ESource::Pivot) || !Clips.Has(Lead))
	{
		return;
	}
	const double Gap = FMath::Frac(PhaseOfClip(Clips, Motion) - Motion.Stride01 + 0.25);
	bSwapFeet = Gap >= 0.5;
	StrideTrim = Gap - 0.25 - (bSwapFeet ? 0.5 : 0.0);
	TrimSec = GEarlyTrimSec; // Already at speed, so only the gentle rate
}

void FMurimHeroAnimDirector::Choose(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	switch (Motion.Phase)
	{
	case EMurimHeroPhase::Start:
		ChooseStart(Clips, Motion, Dt);
		return;
	case EMurimHeroPhase::Stop:
		ChooseStop(Clips, Motion, Dt);
		return;
	case EMurimHeroPhase::Pivot:
		ChoosePivot(Clips, Motion, Dt);
		return;
	case EMurimHeroPhase::Rise:
	case EMurimHeroPhase::Fall:
	case EMurimHeroPhase::Land:
		ChooseAir(Clips, Motion, Dt);
		return;
	case EMurimHeroPhase::Steady:
		ChooseSteady(Clips, Motion, Dt);
		return;
	default:
		ChooseIdle(Clips, Motion, Dt);
	}
}

double FMurimHeroAnimDirector::StopPace() const
{
	if (Source != ESource::Stop || SourceSec < GStopRiseFromSec)
	{
		return 1.0;
	}
	const bool bJog = Lead == EMurimHeroClip::JogStopL || Lead == EMurimHeroClip::JogStopR;
	return bJog ? GJogStopHurry : GSprintStopHurry;
}

void FMurimHeroAnimDirector::ChooseStop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	HandOver(Clips, Motion);
	if (Source != ESource::Stop)
	{
		StopEntrySpeed = Motion.SpeedCmPerSec;
	}
	if (StopEntrySpeed < GStopClipSpeed)
	{
		SetSource(ESource::Stop, EMurimHeroClip::Idle, GStartHalfLifeSec);
		IdleSec += Dt;
		PlayOnce(Clips, EMurimHeroClip::Idle, IdleSec, Dt);
		return;
	}
	const bool bFast = StopEntrySpeed > GFastStopSpeed;
	const bool bLeft = Motion.bPlantLeft != bSwapFeet;
	const EMurimHeroClip Left = bFast ? EMurimHeroClip::SprintStopL : EMurimHeroClip::JogStopL;
	const EMurimHeroClip Right = bFast ? EMurimHeroClip::SprintStopR : EMurimHeroClip::JogStopR;
	SetSource(ESource::Stop, Source == ESource::Stop ? Lead : (bLeft ? Left : Right), GQuickHalfLifeSec);
	PlayOnce(Clips, Lead, SourceSec, Dt);
}

void FMurimHeroAnimDirector::ChoosePivot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const double At = Motion.PhaseAlpha * (Clips.Has(Lead) ? Clips.Fact(Lead).DurationSec : 0.0);
	if (Source == ESource::Pivot && At < SourceSec - 0.15) // Turned back before the first pivot was over
	{
		HandOver(Clips, Motion);
		Source = ESource::Loop;
	}
	const bool bRunning = Source == ESource::Pivot;
	if (!bRunning && (Source == ESource::Start || Motion.SpeedCmPerSec < GSlowPivotSpeed || Motion.PhaseAlpha > 0.3))
	{
		ChooseStart(Clips, Motion, Dt);
		return;
	}
	// The torso already leads the way she will turn. Planting the left foot carries her round to the right.
	const double Way = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
	const bool bLeftFoot = FMath::Abs(Way) > 0.5 ? Way > 0.0 : Motion.bPlantLeft;
	const EMurimHeroClip Clip = bRunning ? Lead : bLeftFoot ? EMurimHeroClip::PivotL : EMurimHeroClip::PivotR;
	SetSource(ESource::Pivot, Clip, GQuickHalfLifeSec);
	if (!Clips.Has(Clip))
	{
		ChooseLoop(Clips, Motion, 1.0);
		return;
	}
	// The model may change its mind about the pivot. The clip hurries or lingers instead of jumping.
	const double Wanted = Motion.PhaseAlpha * Clips.Fact(Clip).DurationSec;
	SourceSec = Score.bNewSource ? Wanted : FMath::Clamp(Wanted, SourceSec - 0.5 * Dt, SourceSec + Dt);
	PlayOnce(Clips, Clip, SourceSec, Dt);
}

void FMurimHeroAnimDirector::ChooseStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const EMurimHeroClip Clip = Motion.Gait == EMurimHeroGait::Sprint ? EMurimHeroClip::SprintStart
	                            : Motion.Gait == EMurimHeroGait::Jog  ? EMurimHeroClip::JogStart
	                                                                  : EMurimHeroClip::Count;
	const bool bFromRest = Source != ESource::Start && Motion.SpeedCmPerSec < GSlowPivotSpeed;
	const bool bGoesOn = Source == ESource::Start && Lead == Clip;
	if (Clips.Has(Clip) && !Motion.bStairs && (bFromRest || bGoesOn))
	{
		SetSource(ESource::Start, Clip, GStartHalfLifeSec);
		if (SourceSec < Clips.Fact(Clip).DurationSec)
		{
			PlayOnce(Clips, Clip, SourceSec, Dt);
			return;
		}
	}
	if (bFromRest && Source != ESource::Loop && Source != ESource::Stairs)
	{
		// A foot at rest stands under her, not a step ahead. Setting off from mid stance keeps the first step short.
		StrideTrim = GSetOffStride;
		TrimSec = 0.0;
	}
	HandOver(Clips, Motion);
	SetSource(ESource::Loop, LoopFor(Motion.Gait), GStrideHalfLifeSec);
	Play(Clips, Motion, LoopFor(Motion.Gait), 1.0);
}

void FMurimHeroAnimDirector::ChooseSteady(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const bool bStairs = Motion.bStairs && Motion.TreadDepthCm > 0.0;
	if (Source == ESource::Start && !bStairs)
	{
		ChooseStart(Clips, Motion, Dt); // The clip runs on until it has become the loop
		return;
	}
	HandOver(Clips, Motion);
	SetSource(bStairs ? ESource::Stairs : ESource::Loop,
	          bStairs ? StairFor(Motion.Gait, Motion.RiseCm > 0.0) : EMurimHeroClip::Count, GStrideHalfLifeSec);
	ChooseLoop(Clips, Motion, 1.0);
}

void FMurimHeroAnimDirector::Play(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip,
                                  double Weight)
{
	bByStride = true;
	if (Score.bNewSource) // The stride may have been set anew, as on a landing
	{
		LastStride01 = FMath::Frac(StrideOf(Motion) - Motion.StepsPerSec * 0.5 * StepSec);
	}
	Score.Add(Clips.Resolve(Clip), StrideOf(Motion), LastStride01, Weight);
}

void FMurimHeroAnimDirector::ChooseLoop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Weight)
{
	if (Source == ESource::Stairs)
	{
		Play(Clips, Motion, Lead, Weight);
		return;
	}
	if (Source != ESource::Loop)
	{
		Play(Clips, Motion, LoopFor(Motion.Gait), Weight);
		return;
	}
	const double Walk = Clips.Fact(EMurimHeroClip::Walk).SpeedCmPerSec;
	const double Jog = Clips.Fact(EMurimHeroClip::Jog).SpeedCmPerSec;
	const double Sprint = Clips.Fact(EMurimHeroClip::Sprint).SpeedCmPerSec;
	const bool bAll = Clips.Has(EMurimHeroClip::Walk) && Clips.Has(EMurimHeroClip::Jog) &&
	                  Clips.Has(EMurimHeroClip::Sprint) && Walk < Jog && Jog < Sprint;
	if (!bAll)
	{
		Play(Clips, Motion, LoopFor(Motion.Gait), Weight);
		return;
	}
	const double Fast = FMath::Clamp((Motion.SpeedCmPerSec - Jog) / (Sprint - Jog), 0.0, 1.0);
	const double Slow = FMath::Clamp((Jog - Motion.SpeedCmPerSec) / (Jog - Walk), 0.0, 1.0);
	Play(Clips, Motion, EMurimHeroClip::Walk, Weight * (Slow));
	Play(Clips, Motion, EMurimHeroClip::Jog, Weight * (1.0 - Slow - Fast));
	Play(Clips, Motion, EMurimHeroClip::Sprint, Weight * (Fast));
}

void FMurimHeroAnimDirector::ChooseAir(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	HandOver(Clips, Motion);
	if (Motion.Phase == EMurimHeroPhase::Rise)
	{
		const EMurimHeroClip Clip = Source == ESource::Rise                             ? Lead
		                            : Motion.SpeedCmPerSec > GRunJumpSpeed && !bHopping ? EMurimHeroClip::JumpRise
		                                                                                : EMurimHeroClip::JumpRiseStand;
		SetSource(ESource::Rise, Clip, GQuickHalfLifeSec);
		PlayOnce(Clips, Clip, Motion.AirTimeSec, Dt);
		return;
	}
	if (Motion.Phase == EMurimHeroPhase::Fall)
	{
		SetSource(ESource::Fall, EMurimHeroClip::Fall, GRestHalfLifeSec);
		PlayOnce(Clips, EMurimHeroClip::Fall, FMath::Min(SourceSec, GFallStretchedSec), Dt); // Then she stays stretched
		Score.FallSec = SourceSec;
		Score.FallLife = MurimHeroMath::Ease((SourceSec - GFallLifeFromSec) / GFallLifeInSec);
		return;
	}
	const bool bMoving = Motion.SpeedCmPerSec > GRunLandingSpeed && Motion.Gait != EMurimHeroGait::Idle && !bHopping;
	if (bMoving || !Clips.Has(EMurimHeroClip::Land))
	{
		const double Hardness = FMath::Clamp(Motion.LandSpeedCmPerSec / 330.0, 0.4, 1.8);
		Score.SinkCm = GLandSinkCm * Hardness * FMath::Sin(UE_DOUBLE_PI * FMath::Clamp(Motion.PhaseAlpha, 0.0, 1.0));
	}
	SetSource(ESource::Land, bMoving ? EMurimHeroClip::Count : EMurimHeroClip::Land, GQuickHalfLifeSec);
	if (bMoving)
	{
		ChooseLoop(Clips, Motion, 1.0);
		return;
	}
	const double DropCm = FMath::Square(Motion.LandSpeedCmPerSec) / (2.0 * GGravityCmPerSec2);
	LandShare = FMath::Clamp((DropCm - GSoftDropCm) / (GJumpDropCm - GSoftDropCm), GLeastLanding, 1.0);
	PlayLanding(Clips, Dt);
}

/** The clip lands from the height of a jump. After a smaller drop she stays that much nearer to how she stands. */
void FMurimHeroAnimDirector::PlayLanding(const FMurimHeroClipSet& Clips, double Dt)
{
	PlayOnce(Clips, EMurimHeroClip::Land, SourceSec, Dt);
	if (Score.SampleCount == 1 && LandShare < 1.0 && Clips.Has(EMurimHeroClip::Idle))
	{
		Score.Samples[0].Weight = LandShare;
		Score.Add(EMurimHeroClip::Idle, 0.0, 0.0, 1.0 - LandShare); // Where the clip ends as well
	}
}

bool FMurimHeroAnimDirector::WatchTurn(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const double Moved = FRotator::NormalizeAxis(Motion.FacingYawDeg - LastFacingDeg);
	if (FMath::Abs(Moved) > 0.01)
	{
		const double Turned = FRotator::NormalizeAxis(Motion.FacingYawDeg - StillFacingDeg);
		const bool bLeft = Turned < 0.0;
		if (Source != ESource::Turn && FMath::Abs(Turned) > GTurnClipMinDeg * 0.25)
		{
			const EMurimHeroClip Clip = bLeft ? EMurimHeroClip::TurnL90 : EMurimHeroClip::TurnR90;
			if (Clips.Has(Clip))
			{
				SetSource(ESource::Turn, Clip, GStartHalfLifeSec);
			}
		}
	}
	else
	{
		StillFacingDeg = Motion.FacingYawDeg;
	}
	if (Source != ESource::Turn || SourceSec > Clips.Fact(Lead).DurationSec)
	{
		return false;
	}
	PlayOnce(Clips, Lead, SourceSec, Dt);
	return true;
}

void FMurimHeroAnimDirector::ChooseIdle(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const bool bSettling = Source == ESource::Stop && Lead != EMurimHeroClip::Idle && Clips.Has(Clips.Resolve(Lead)) &&
	                       SourceSec < Clips.Fact(Clips.Resolve(Lead)).DurationSec;
	const bool bLanding = Source == ESource::Land && Lead == EMurimHeroClip::Land && Clips.Has(Lead) &&
	                      SourceSec < Clips.Fact(Lead).DurationSec;
	if (bLanding)
	{
		PlayLanding(Clips, Dt);
		return;
	}
	if (bSettling)
	{
		PlayOnce(Clips, Lead, SourceSec, Dt);
		return;
	}
	if (WatchTurn(Clips, Motion, Dt))
	{
		return;
	}
	if (Source == ESource::Shift && SourceSec < Clips.Fact(EMurimHeroClip::IdleShift).DurationSec)
	{
		PlayOnce(Clips, EMurimHeroClip::IdleShift, SourceSec, Dt);
		return;
	}
	if (Source != ESource::Idle)
	{
		NextShiftSec = Random.FRandRange(GMinShiftWaitSec, GMaxShiftWaitSec);
	}
	else if (SourceSec > NextShiftSec && Clips.Has(EMurimHeroClip::IdleShift))
	{
		SetSource(ESource::Shift, EMurimHeroClip::IdleShift, GRestHalfLifeSec);
		PlayOnce(Clips, EMurimHeroClip::IdleShift, 0.0, Dt);
		return;
	}
	SetSource(ESource::Idle, EMurimHeroClip::Idle, GRestHalfLifeSec);
	IdleSec += Dt;
	PlayOnce(Clips, EMurimHeroClip::Idle, IdleSec, Dt);
}

void FMurimHeroAnimDirector::PlayOnce(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, double Sec, double Dt)
{
	const EMurimHeroClip Found = Clips.Resolve(Clip);
	if (Found == EMurimHeroClip::Count)
	{
		return;
	}
	Score.LeadShare = Clips.FeetOf(Found).TurnDeg.IsEmpty() ? 1.0 : 0.0;
	const FMurimHeroClipFact& Fact = Clips.Fact(Found);
	const double At = Sec / Fact.DurationSec;
	const double Earlier = (Sec - Dt) / Fact.DurationSec;
	if (Fact.bLoop)
	{
		Score.Add(Found, FMath::Frac(At), FMath::Frac(Earlier), 1.0);
		return;
	}
	Score.Add(Found, FMath::Clamp(At, 0.0, 1.0), FMath::Clamp(Earlier, 0.0, 1.0), 1.0);
}

void FMurimHeroAnimDirector::PlanByStride(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion)
{
	PlanLoopFoot(Clips, Motion, 0);
	PlanLoopFoot(Clips, Motion, 1);
}

bool FMurimHeroAnimDirector::FollowContact(FContact& Contact, double Since, double Ground, double RealStrideCm,
                                           double MostCm) const
{
	const bool bStruck = !bWasByStride || Since < Contact.LastSince - 0.5;
	Contact.LastSince = Since;
	Contact.RunCm = bStruck ? Since * RealStrideCm : Contact.RunCm + StepCm;
	Contact.MostCm = bStruck ? MostCm : FMath::Min(Contact.MostCm, MostCm);
	if (bStruck || Since < Contact.LiftAt - 1.0e-6) // A new step, or a stop that takes a barely lifted foot back
	{
		Contact.LiftAt = -1.0;
	}
	// A slower gait keeps its feet down for more of the stride, but no leg covers more ground than the clips let it.
	if (Contact.LiftAt < 0.0 && (Since > Ground || Contact.RunCm > Contact.MostCm))
	{
		Contact.LiftAt = FMath::Min(Since, Ground);
	}
	return Contact.LiftAt < 0.0;
}

FMurimHeroAnimDirector::FLoopStep FMurimHeroAnimDirector::MixSteps(const FMurimHeroClipSet& Clips, int32 Side) const
{
	FLoopStep Mixed;
	double Total = 0.0;
	for (int32 Index = 0; Index < Score.SampleCount; ++Index)
	{
		const FMurimHeroSample& Sample = Score.Samples[Index];
		if (Sample.Clip != EMurimHeroClip::Count && Clips.Fact(Sample.Clip).bLoop &&
		    Clips.FeetOf(Sample.Clip).Steps[Side].TravelCm > 1.0)
		{
			Mixed.Steps[Mixed.Count] = &Clips.FeetOf(Sample.Clip).Steps[Side];
			Mixed.Shares[Mixed.Count++] = Sample.Weight;
			Total += Sample.Weight;
		}
	}
	const double Beat = Side == 0 ? 0.0 : 0.5;
	Mixed.Ground = Mixed.Count == 0 ? 0.35 : 0.0;
	for (int32 Index = 0; Index < Mixed.Count; ++Index)
	{
		const FMurimHeroStep& Step = *Mixed.Steps[Index];
		const double Share = Mixed.Shares[Index] /= Total;
		Mixed.Strike += (FMath::Frac(Step.Strike - Beat + 0.5) - 0.5) * Share;
		Mixed.Ground += (Step.Lift - Step.Strike) * Share;
		Mixed.TravelCm += Step.TravelCm * Share;
		Mixed.GroundCm += (Step.Lift - Step.Strike) * Step.TravelCm * Share;
		Mixed.PrintCm += Step.StrikeCm * Share;
		Mixed.YawDeg += Step.StrikeYawDeg * Share;
	}
	Mixed.Strike += Beat;
	return Mixed;
}

void FMurimHeroAnimDirector::PlanLoopFoot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, int32 Side)
{
	const FLoopStep Step = MixSteps(Clips, Side);
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	Plan = FMurimHeroFootPlan{};
	Plan.YawDeg = Step.YawDeg;
	const double StridesPerSec = FMath::Max(Motion.StepsPerSec * 0.5, 0.6);
	const double RealStride =
	    Motion.StepLengthCm > 1.0 ? Motion.StepLengthCm * 2.0 : Motion.SpeedCmPerSec / StridesPerSec;
	const double Stretch = Step.TravelCm > 1.0 ? FMath::Clamp(RealStride / Step.TravelCm, 0.15, 1.5) : 1.0;
	const double Since = PhaseSince(StrideOf(Motion), Step.Strike);
	// Signed: a stop may set a barely lifted foot back down.
	const double Moved = FMath::Frac(StrideOf(Motion) - LastStride01 + 0.5) - 0.5;
	const double MostCm = Step.Count == 0 ? 1.0e6 : Step.GroundCm * FMath::Max(1.0, Stretch) * GContactSlack;
	Plan.bPlant = FollowContact(Contacts[Side], Since, Step.Ground, RealStride, MostCm);
	Plan.PrintCm = FVector2D(Step.PrintCm.X * Stretch, Step.PrintCm.Y);
	if (Plan.bPlant)
	{
		Plan.PrintCm.X -= Since * RealStride;
		Plan.SecToLift =
		    FMath::Min((Step.Ground - Since) / StridesPerSec,
		               (Contacts[Side].MostCm - Contacts[Side].RunCm) / FMath::Max(Motion.SpeedCmPerSec, 1.0));
		return;
	}
	const double Ground = Contacts[Side].LiftAt;
	const double Alpha = (Since - Ground) / FMath::Max(1.0 - Ground, 0.05);
	const double Earlier = FMath::Clamp(Alpha - Moved / FMath::Max(1.0 - Ground, 0.05), 0.0, 1.0);
	for (int32 Index = 0; Index < Step.Count; ++Index)
	{
		const double Share = Step.Shares[Index];
		Plan.Swing += ReadCurve(Step.Steps[Index]->Reach, Alpha) * Share;
		Plan.EarlierSwing += ReadCurve(Step.Steps[Index]->Reach, Earlier) * Share;
		Plan.ArcCm += ReadCurve(Step.Steps[Index]->ArcCm, Alpha) * Share;
	}
	Plan.SecToStrike = (1.0 - Since) / StridesPerSec;
}

void FMurimHeroAnimDirector::PlanByClip(const FMurimHeroClipSet& Clips, double Dt)
{
	PlanClipFoot(Clips, 0, Dt);
	PlanClipFoot(Clips, 1, Dt);
	const bool bAir = Source == ESource::Rise || Source == ESource::Fall;
	Score.Feet[0].bAir = bAir;
	Score.Feet[1].bAir = bAir;
}

FClipSpan FMurimHeroAnimDirector::SpanFor(const FMurimHeroClipFact& Fact, int32 Side, double Time01)
{
	const FClipSpan Span = SpanAt(Fact.Planted[Side], Time01);
	if (Score.bNewSource)
	{
		const bool bSwinging = !Score.Feet[Side].bPlant && !Score.Feet[Side].bAir;
		const bool bNearlyOver =
		    Span.bPlanted && Span.End < 1.0 && (Span.End - Time01) * Fact.DurationSec < GShortestStandSec;
		SkipFrom[Side] = Time01;
		SkipUntil[Side] = bSwinging && bNearlyOver ? Span.End : 0.0;
	}
	const bool bSkipping =
	    SkipUntil[Side] > 0.0 && (Span.bPlanted ? Time01 <= SkipUntil[Side] : Span.Start == SkipUntil[Side]);
	if (!bSkipping)
	{
		return Span;
	}
	const FClipSpan Next = SpanAt(Fact.Planted[Side], FMath::Min(1.0, SkipUntil[Side] + 1.0e-6));
	return FClipSpan{false, SkipFrom[Side], Next.End};
}

void FMurimHeroAnimDirector::PlanClipFoot(const FMurimHeroClipSet& Clips, int32 Side, double Dt)
{
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const EMurimHeroClip Clip = Score.SampleCount > 0 ? Score.Samples[0].Clip : EMurimHeroClip::Count;
	if (Clip == EMurimHeroClip::Count || !Clips.FeetOf(Clip).bMeasured)
	{
		Plan = FMurimHeroFootPlan{};
		Plan.PrintCm = FVector2D(0.0, Side == 0 ? -10.0 : 10.0);
		return;
	}
	const FMurimHeroClipFact& Fact = Clips.Fact(Clip);
	const FMurimHeroClipFeet& Feet = Clips.FeetOf(Clip);
	const double Time01 = Score.Samples[0].Time01;
	const bool bRests = Source == ESource::Idle || Source == ESource::Shift || Fact.Planted[Side].IsEmpty();
	const FClipSpan Span = bRests ? FClipSpan{true, 0.0, 1.0} : SpanFor(Fact, Side, Time01);
	Plan = FMurimHeroFootPlan{};
	Plan.bPlant = Span.bPlanted;
	const double Aim = Span.bPlanted ? Time01 : Span.End;
	const FMurimHeroPrint Print = Feet.PrintAt(Side, Aim);
	Plan.PrintCm = FVector2D(Print.BallCm.X, Print.BallCm.Y);
	Plan.YawDeg = Print.YawDeg;
	if (Span.bPlanted)
	{
		// A resting clip has no travel of its own, so its feet aim for where the hero comes to rest.
		Plan.SecToStrike = bRests ? GRestAimSec : 0.0;
		Plan.SecToLift = bRests ? GRestStaySec : (Span.End - Time01) * Fact.DurationSec;
		return;
	}
	PlanClipSwing(Clips, Side, Span, Dt);
}

void FMurimHeroAnimDirector::PlanClipSwing(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span, double Dt)
{
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const FMurimHeroClipFact& Fact = Clips.Fact(Score.Samples[0].Clip);
	const FMurimHeroClipFeet& Feet = Clips.FeetOf(Score.Samples[0].Clip);
	const double Time01 = Score.Samples[0].Time01;
	if (Span.End >= 1.0 && (Source == ESource::Start || Source == ESource::Pivot))
	{
		SwingIntoLoop(Clips, Side, Span.Start * Fact.DurationSec, Dt);
		return;
	}
	const double Length = FMath::Max(Span.End - Span.Start, 1.0e-3);
	const double Alpha = (Time01 - Span.Start) / Length;
	// A pivot or a stop may run its clip faster or slower than the clock.
	const double Ran = Score.bNewSource ? Dt : SourceSec - LastSourceSec;
	const double Earlier = Alpha - Ran / (Fact.DurationSec * Length);
	Plan.Swing = MurimHeroMath::Ease(Alpha);
	Plan.EarlierSwing = MurimHeroMath::Ease(Earlier);
	Plan.SecToStrike = (Span.End - Time01) * Fact.DurationSec;
	if (Span.Start < SkipUntil[Side])
	{
		Plan.ArcCm = GSkippedArcCm * FMath::Sin(UE_DOUBLE_PI * Alpha); // The clip has this foot on the ground
		return;
	}
	const double To = Feet.PrintAt(Side, Span.End).BallCm.Z;
	// A clip may begin with this foot high in the air. Only a lift-off within the clip is ground to measure from.
	const double From = Span.Start > 0.0 ? Feet.PrintAt(Side, Span.Start).BallCm.Z : To;
	Plan.ArcCm = FMath::Max(0.0, Feet.PrintAt(Side, Time01).BallCm.Z - FMath::Lerp(From, To, Alpha));
}

void FMurimHeroAnimDirector::SwingIntoLoop(const FMurimHeroClipSet& Clips, int32 Side, double LiftSec, double Dt)
{
	// The clip becomes the loop while this foot is still in the air. It lands on the loop's next strike.
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const EMurimHeroClip Loop =
	    Clips.Resolve(Lead == EMurimHeroClip::JogStart ? EMurimHeroClip::Jog : EMurimHeroClip::Sprint);
	if (Loop == EMurimHeroClip::Count)
	{
		return;
	}
	const FMurimHeroStep& Step = Clips.FeetOf(Loop).Steps[Side];
	const double Joined = Lead == EMurimHeroClip::PivotR ? 0.5 : 0.0;
	const double Duration = Clips.Fact(Lead).DurationSec;
	const double StrikeSec = Duration + FMath::Frac(Step.Strike - Joined) * Clips.Fact(Loop).DurationSec;
	const double Length = FMath::Max(StrikeSec - LiftSec, 0.05);
	const double Alpha = (SourceSec - LiftSec) / Length;
	Plan.PrintCm = FVector2D(Step.StrikeCm.X, Step.StrikeCm.Y);
	Plan.YawDeg = Step.StrikeYawDeg;
	Plan.Swing = MurimHeroMath::Ease(Alpha);
	Plan.EarlierSwing = MurimHeroMath::Ease(Alpha - Dt / Length);
	Plan.SecToStrike = StrikeSec - SourceSec;
	Plan.ArcCm = FMath::Max(0.0, Clips.FeetOf(Lead).PrintAt(Side, SourceSec / Duration).BallCm.Z);
}
