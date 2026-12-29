#include "Hero/MurimHeroAnimDirector.h"

namespace
{
constexpr double GQuickHalfLifeSec = 0.035; // Answers that must read within two frames
constexpr double GStartHalfLifeSec = 0.045;
constexpr double GFirstTreadSec = 0.22; // How far ahead to allow for the change in stride at the edge of a flight
constexpr double GStrideHalfLifeSec = 0.07;
constexpr double GRestHalfLifeSec = 0.12;
constexpr double GUpperChangeSec = 0.4;
constexpr double GUpperToSprintSec = 0.25; // The chest goes with the first push
constexpr double GUpperHalfLifeSec = 0.02;
constexpr double GMinShiftWaitSec = 9.0;
constexpr double GMaxShiftWaitSec = 17.0;
constexpr double GRunLandingSpeed = 80.0; // Slower landings play the clip, faster ones keep the stride
constexpr double GLandSinkCm = 9.0;
constexpr double GFallsOnShare = 0.6; // Of the fall, in the hips. Stopped with the body they would straighten the knee
constexpr double GHardestFall = 450.0;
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
constexpr double GRunJumpSpeed = 20.0;    // From a stand both toes push until 0.16 s. Faster, they would slide
constexpr double GStopRiseFromSec = 0.26; // The weight is caught by now. From here the stop clips play faster
constexpr double GJogStopHurry = 1.7;
constexpr double GSprintStopHurry = 1.5;
constexpr double GFallStretchedSec = 0.336;
constexpr double GFallLifeFromSec = 0.45;
constexpr double GFallLifeInSec = 0.6;
// Both starts lift the right foot first and gain speed alike. Until it strikes one can become the other.
constexpr double GSameStartSec = 10.0 / 60.0; // The jog plants the right foot on key ten.
// Nothing she does herself changes her speed this fast. A wall does, and the gaits would swap in one frame.
constexpr double GKnockCmPerSec2 = 4000.0;
constexpr double GSlowPivotSpeed = 120.0; // A pivot from less than this drives off like a start
constexpr double GStopClipSpeed = 220.0;  // A walk stops within its own step
constexpr double GFastStopSpeed = 480.0;
constexpr double GFullLeanSpeed = 300.0; // Reached 0.2 s after the key
constexpr double GHurrySlackCm = 6.0;
constexpr double GTurningSlackCm = 0.0;
constexpr double GLeastLeftSec = 0.03;
constexpr double GShortensSec = 0.9;
constexpr double GShortensBy = 1.25;
constexpr double GMostHurry = 1.6;
constexpr double GShortStep = 0.4;     // Of the way a foot lands ahead of her, at the most hurry
constexpr double GStillLanding = 0.05; // Of the stride, after a strike
constexpr double GAllButStruck = -0.08;
constexpr double GLeastDownSec = 0.05;
constexpr double GComesDownSec = 0.13;
constexpr double GComesDownCmPerSec = 300.0;
constexpr double GIsUpCm = 2.0;
constexpr double GLandsByShare = 0.6; // Of a contact. A foot that comes down behind her still has this much of it left
constexpr double GCrossingLegsSec = 0.07;
constexpr double GAirStopFrom = -1.0 / 3.0; // The airborne stop begins twelve jog frames before the strike.
constexpr double GMostPivotAheadSec = 0.12;
constexpr double GSlowestPivotRate = 0.5;
constexpr double GPlantsSoonerSec = 0.032;
constexpr double GPlantIsOver = 0.36; // Of the stride, since the phase the clip begins with
constexpr double GJogPivotSec = 0.47;
constexpr double GJogPivotRise = 0.8;
constexpr double GLeftBehindCm = 3.0;
constexpr double GSwingsDownSec = 0.055;
constexpr double GTurnsDeg = 4.0; // The torso leads by this much, so she turns
constexpr double GAfterTurnSec = 0.6;
constexpr double GForgetsCmPerSec2 = 300.0;
constexpr double GMostAfterTurnSec = 3.0;
constexpr double GMostAsideCm = 30.0;
constexpr double GStrayCm = 7.0;
constexpr double GMoreToTurnDeg = 60.0;
constexpr double GHurryPerSec = 80.0;
constexpr double GContactSlack = 1.02; // Steady gaits end a contact by the stride, never by the distance
constexpr double GRestStaySec = 1.0;
constexpr double GShortContact = 0.8;
constexpr double GShortContactSec = 0.05;
constexpr double GShortestStandSec = 0.14;
constexpr double GStrikeReachCm = 41.0; // Most of a running step she can put ahead of her at contact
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

EMurimHeroClip StartFor(EMurimHeroGait Gait)
{
	switch (Gait)
	{
	case EMurimHeroGait::Sprint:
		return EMurimHeroClip::SprintStart;
	case EMurimHeroGait::Jog:
		return EMurimHeroClip::JogStart;
	default:
		return EMurimHeroClip::Count;
	}
}

bool IsJogPivot(EMurimHeroClip Clip)
{
	return Clip == EMurimHeroClip::JogPivotL || Clip == EMurimHeroClip::JogPivotR;
}

bool IsAirStop(EMurimHeroClip Clip)
{
	return Clip == EMurimHeroClip::JogStopAirL || Clip == EMurimHeroClip::JogStopAirR;
}

bool IsLeap(EMurimHeroClip Clip)
{
	return Clip == EMurimHeroClip::JumpRunL || Clip == EMurimHeroClip::JumpRunR;
}

bool EndsOnRight(EMurimHeroClip Clip)
{
	return Clip == EMurimHeroClip::PivotR || Clip == EMurimHeroClip::JogPivotR;
}

/** Where a foot leaves the ground relative to the body in a steady stride. */
double LiftXCm(const FMurimHeroStep& Step)
{
	return Step.StrikeCm.X - (Step.Lift - Step.Strike) * Step.TravelCm;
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
template <typename T> T ReadCurve(const TStaticArray<T, FMurimHeroStep::Points>& Curve, double Alpha)
{
	const double At = FMath::Clamp(Alpha, 0.0, 1.0) * (FMurimHeroStep::Points - 1);
	const int32 Low = FMath::Min(FMath::FloorToInt32(At), FMurimHeroStep::Points - 2);
	return FMath::Lerp(Curve[Low], Curve[Low + 1], At - Low);
}

/** How far a phase lies past a mark, 0 to 1. */
double PhaseSince(double Phase, double Mark)
{
	const double Past = FMath::Frac(Phase - Mark);
	// Adding the handover offset can leave a strike a rounding error short of the next loop.
	return Past >= 1.0 - UE_DOUBLE_SMALL_NUMBER ? 0.0 : Past;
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

void FMurimHeroScore::Add(EMurimHeroClip Clip, double Time01, double EarlierTime01, double Weight, double UpperWeight)
{
	if (SampleCount < MaxSamples && FMath::Max(Weight, UpperWeight) > 1.0e-3)
	{
		Samples[SampleCount++] = FMurimHeroSample{Clip, Time01, EarlierTime01, Weight, UpperWeight};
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
	Score.LegHalfLifeSec = 0.0;
	Source = NewSource;
	Lead = NewLead;
	SourceSec = 0.0;
}

const FMurimHeroScore& FMurimHeroAnimDirector::Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
                                                    double Dt, bool bHop, const FMurimHeroStance& Stance)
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
	Score.SinkCm = Score.SinksCmPerSec = 0.0;
	Score.FallLife = 0.0;
	Score.bStanding = Motion.Phase == EMurimHeroPhase::Idle;
	Score.LeadShare = 1.0;
	Score.bOnTreads = false;
	Score.bComesToRest = false;
	bWasByStride = bByStride;
	bByStride = false;
	LastSourceSec = SourceSec;
	SourceSec += Dt * StopPace();
	StepSec = Dt;
	StepCm = Motion.SpeedCmPerSec * Dt;
	LastStance = Stance;
	FadeTrim(Motion, Dt);
	HurryStride(Clips.Fact(EMurimHeroClip::Walk).SpeedCmPerSec, Motion, Stance, Dt);
	Score.bWalks = Motion.Gait == EMurimHeroGait::Walk;
	Choose(Clips, Motion, Dt);
	if (bByStride)
	{
		PlanByStride(Clips, Motion);
	}
	else
	{
		PlanByClip(Clips, Motion, Dt);
	}
	FinishScore(Clips, Motion, Dt);
	return Score;
}

void FMurimHeroAnimDirector::FinishScore(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	LastStride01 = StrideOf(Motion);
	LastCmPerSec = Motion.SpeedCmPerSec;
	FastCmPerSec =
	    FMath::Max(Motion.SpeedCmPerSec, FastCmPerSec - GForgetsCmPerSec2 * Dt); // A stop is still part of it
	Score.bSprints = (Source == ESource::Pivot ? PivotEntrySpeed : FastCmPerSec) >= GFastStopSpeed;
	Score.bTurnsOnBall = Source == ESource::Pivot && Clips.Has(Lead);
	bBrakingInPivot = Score.bTurnsOnBall && Motion.BrakeLeftSec > 0.0;
	Score.bTurning = bTurning || Motion.Phase == EMurimHeroPhase::Pivot;
	Score.bPaces = Source == ESource::Loop && !Motion.bStairs;
	Score.bStarts = Source == ESource::Start && !Motion.bStairs;
	Score.bLeans = Score.bPaces || Score.bStarts;
	Score.bMayLag = (Source == ESource::Loop && bTurning && Motion.Gait == EMurimHeroGait::Walk &&
	                 Motion.SpeedCmPerSec < GStopClipSpeed) ||
	                (Source == ESource::Pivot && Clips.Has(Lead) && PivotEntrySpeed < GFastStopSpeed);
	LastFacingDeg = Motion.FacingYawDeg;
	LastLeadDeg = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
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
	const double Gone = FMath::Clamp(StrideTrim, -Most, Most);
	StrideTrim -= Gone;
	TrimPerSec = Dt > 0.0 ? -Gone / Dt : 0.0;
}

/** How long the body stays near enough to a standing foot, on the way it goes and with the turn it is in. */
double FMurimHeroAnimDirector::StandsFor(const FMurimHeroMotion& Motion, const FVector2D& AtCm, int32 Side,
                                         double Dt) const
{
	constexpr double SliceSec = 1.0 / 60.0;
	const double LeadDeg = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
	const double RateDeg =
	    FMath::Abs(FRotator::NormalizeAxis(Motion.FacingYawDeg - LastFacingDeg)) / FMath::Max(Dt, 1.0e-3);
	// The torso leads by no more than its own limit. Then there is more to come than it shows.
	const bool bMore = FMath::Abs(LeadDeg) > FMath::Abs(LastLeadDeg) - 0.01;
	double ToTurn = bMore ? GMoreToTurnDeg : FMath::Abs(LeadDeg);
	const FReach& Reach = Reaches[Side];
	// Once she goes straight a foot leaves by the stride again, right at the end of its reach.
	const double SlackCm = FMath::Abs(LeadDeg) > GTurnsDeg ? GTurningSlackCm : GHurrySlackCm;
	const auto IsNear = [&Reach, SlackCm](const FVector2D& Foot)
	{
		// Behind her a heel comes up and the leg reaches further. To the side it does not.
		const double Along = Foot.X / ((Foot.X < 0.0 ? Reach.BackCm : Reach.FrontCm) + SlackCm);
		const double Across = (Foot.Y - Reach.AsideCm) / GMostAsideCm;
		return Along * Along + Across * Across < 1.0;
	};
	FVector2D At = AtCm;
	for (double Sec = 0.0; Sec < 0.6; Sec += SliceSec)
	{
		if (!IsNear(At))
		{
			return Sec;
		}
		const double Turn = FMath::Min(RateDeg * SliceSec, ToTurn);
		ToTurn -= Turn;
		At.X -= Motion.SpeedCmPerSec * SliceSec;
		At = At.GetRotated(-FMath::Sign(LeadDeg) * Turn);
	}
	return 0.6;
}

/** Whether she turns, or a foot is still where a turn has left it. */
void FMurimHeroAnimDirector::WatchTurning(const FMurimHeroMotion& Motion, const FMurimHeroStance& Stance, double Dt)
{
	const double LeadDeg = FMath::Abs(FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg));
	// A short correction may finish within this frame. In that case the
	// torso is already square but the previous support is still off line.
	const double Turned = FMath::Abs(FRotator::NormalizeAxis(Motion.FacingYawDeg - LastFacingDeg));
	const bool bSteers = LeadDeg > GTurnsDeg || (Motion.Gait != EMurimHeroGait::Walk && Turned > 60.0 * Dt);
	SinceTurnSec = Source != ESource::Loop && Source != ESource::Start ? 1.0e6 : bSteers ? 0.0 : SinceTurnSec + Dt;
	// A step cut short by a turn leaves the next contact short as well. It ends once every foot is in its place.
	bool bAstray = false;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		bAstray |= Stance.bStands[Side] && Score.Feet[Side].bPlant &&
		           FVector2D::Distance(Stance.AtCm[Side], Score.Feet[Side].PrintCm) > GStrayCm;
	}
	bTurning = SinceTurnSec < GAfterTurnSec || (bTurning && SinceTurnSec < GMostAfterTurnSec && bAstray);
}

/** How much faster the stride has to run, so that each standing foot lifts before her body has turned away from it. */
double FMurimHeroAnimDirector::HurryForFeet(const FMurimHeroMotion& Motion, const FMurimHeroStance& Stance,
                                            double Dt) const
{
	double Want = 1.0;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroFootPlan& Plan = Score.Feet[Side];
		// A foot that is where the loop has it needs nothing.
		const double Off = FVector2D::Distance(Stance.AtCm[Side], Plan.PrintCm);
		if (Stance.bStands[Side] && Plan.bPlant && Off > 0.5 * GStrayCm)
		{
			const double Share = FMath::Min(1.0, Off / GStrayCm - 0.5);
			const double LeftSec = FMath::Max(StandsFor(Motion, Stance.AtCm[Side], Side, Dt), GLeastLeftSec);
			Want = FMath::Max(Want, FMath::Lerp(1.0, Plan.SecToLift * Hurry / LeftSec, Share));
		}
	}
	// The one that stood had to let go. The other comes down before anything else.
	const bool bNoneStands = !Stance.bStands[0] && !Stance.bStands[1];
	return bNoneStands && Hurry > 1.0 ? GMostHurry : Want;
}

/** The clips run ahead of the model's stride by what they hurry. */
void FMurimHeroAnimDirector::RunAhead(double StepsPerSec, double Dt)
{
	StrideTrim += (Hurry - 1.0) * StepsPerSec * 0.5 * Dt;
	TrimSec = GEarlyTrimSec; // From here it goes back at the gentle rate
	if (StrideTrim > 0.25)
	{
		// More than half a step ahead. The other foot is nearer to the model's stride now.
		StrideTrim -= 0.5;
		bSwapFeet = !bSwapFeet;
	}
}

void FMurimHeroAnimDirector::HurryStride(double WalkSpeed, const FMurimHeroMotion& Motion,
                                         const FMurimHeroStance& Stance, double Dt)
{
	WatchTurning(Motion, Stance, Dt);
	const bool bWalks = Source == ESource::Loop && Motion.Phase == EMurimHeroPhase::Steady && !Motion.bStairs &&
	                    Motion.Gait == EMurimHeroGait::Walk;
	const bool bLoops = bWalks && bTurning && Motion.SpeedCmPerSec < GStopClipSpeed;
	// Out of a jog she gets into the walk by a few short quick steps, not by a last long one.
	const bool bSlows = bWalks && Motion.SpeedCmPerSec > WalkSpeed + 5.0;
	SinceFastSec = bSlows ? 0.0 : bWalks ? SinceFastSec + Dt : 1.0e6;
	const bool bShortens = SinceFastSec < GShortensSec;
	if (!bLoops && !bShortens)
	{
		Hurry = 1.0;
		return;
	}
	const double Shortens = bShortens ? FMath::Lerp(GShortensBy, 1.0, SinceFastSec / GShortensSec) : 1.0;
	const double Want = FMath::Min(FMath::Max(Shortens, bLoops ? HurryForFeet(Motion, Stance, Dt) : 1.0), GMostHurry);
	Hurry = FMath::Max(1.0, Hurry + FMath::Clamp(Want - Hurry, -GHurryPerSec * Dt, GHurryPerSec * Dt));
	if (Hurry > 1.0)
	{
		RunAhead(Motion.StepsPerSec, Dt);
	}
}

/** Where in the stride of the loops a start or a pivot is by now. */
double FMurimHeroAnimDirector::PhaseOfClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion) const
{
	const FMurimHeroClipFact& Fact = Clips.Fact(Lead);
	const double StridesPerSec = FMath::Max(Motion.StepsPerSec * 0.5, 0.6);
	const double Time01 = FMath::Clamp(SourceSec / Fact.DurationSec, 0.0, 1.0);
	// These clips end in the loop with the left foot striking. PivotR ends on the right.
	double Beat = EndsOnRight(Lead) ? 0.5 : 0.0;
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
	// A glancing hit can request a pivot for just one step of the simulation.
	// If she resumes the run during braking, the stride clock still belongs
	// to the incoming foot. Joining at the pivot's exit would swap her feet.
	if (bBrakingInPivot && (Motion.Phase == EMurimHeroPhase::Start || Motion.Phase == EMurimHeroPhase::Steady))
	{
		return;
	}
	JoinStrideAt(PhaseOfClip(Clips, Motion), Motion);
}

void FMurimHeroAnimDirector::JoinStrideAt(double Phase01, const FMurimHeroMotion& Motion)
{
	const double Gap = FMath::Frac(Phase01 - Motion.Stride01 + 0.25);
	bSwapFeet = Gap >= 0.5;
	StrideTrim = Gap - 0.25 - (bSwapFeet ? 0.5 : 0.0);
	TrimSec = GEarlyTrimSec; // Already at speed, so only the gentle rate
}

/**
 * Out of a jump both feet come down under her, and a strike in the loops is a step ahead of her. The stride goes on
 * from where the leading foot really is in its contact. Begun at the strike that foot would skid there over the ground.
 */
void FMurimHeroAnimDirector::JoinOnLanding(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion)
{
	const EMurimHeroClip Loop = Clips.Resolve(LoopFor(Motion.Gait));
	if (Loop == EMurimHeroClip::Count || !Clips.FeetOf(Loop).bMeasured)
	{
		return;
	}
	const int32 Side = LastStance.AtCm[0].X >= LastStance.AtCm[1].X ? 0 : 1;
	const FMurimHeroStep& Step = Clips.FeetOf(Loop).Steps[Side];
	const double StrideCm = Motion.StepLengthCm * 2.0;
	if (Step.TravelCm <= 1.0 || StrideCm <= 1.0)
	{
		return;
	}
	const double StrikeCm = Step.StrikeCm.X * FMath::Clamp(StrideCm / Step.TravelCm, 0.15, 1.5);
	const double Most = (Step.Lift - Step.Strike) * GLandsByShare;
	const double Since = FMath::Clamp((StrikeCm - LastStance.AtCm[Side].X - StepCm) / StrideCm, 0.0, Most);
	JoinStrideAt(Step.Strike + Since, Motion);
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

FMurimHeroAnimDirector::FClipEntry FMurimHeroAnimDirector::SprintStopEntry(const FMurimHeroClipSet& Clips) const
{
	// These begin on the foot that has just struck. The model names the one it means to stop on, a step later.
	const int32 Side = FootOfWeight();
	const auto ClipOf = [](int32 Foot)
	{ return Foot == 0 ? EMurimHeroClip::SprintStopL : EMurimHeroClip::SprintStopR; };
	// One about to push off has no weight left to give. The other foot is on its way down already and brakes
	// instead, also where this clip would have it down at once: its knee would snap straight, or it would stay
	// behind her.
	const double Since = StandingSince(Clips, ClipOf(Side), Side);
	const FMurimHeroClipFact& Fact = Clips.Fact(ClipOf(Side));
	const double Strikes = Fact.Planted[1 - Side].IsEmpty() ? UE_BIG_NUMBER : Fact.Planted[1 - Side][0].Start;
	const double Needs = FMath::Min(Score.Feet[1 - Side].SecToStrike, GSwingsDownSec);
	const bool bTooLate = Since < 0.0 || Strikes * Fact.DurationSec - Since < Needs;
	return bTooLate ? FClipEntry{ClipOf(1 - Side)} : FClipEntry{ClipOf(Side), Since};
}

/** The stop that begins with her feet where the stride has them: on the ground, or one of them on its way down. */
FMurimHeroAnimDirector::FClipEntry FMurimHeroAnimDirector::StopEntry(const FMurimHeroClipSet& Clips,
                                                                     const FMurimHeroMotion& Motion) const
{
	if (StopEntrySpeed > GFastStopSpeed)
	{
		return SprintStopEntry(Clips);
	}
	const bool bInAir = Clips.Has(EMurimHeroClip::JogStopAirL) && Clips.Has(EMurimHeroClip::JogStopAirR);
	if (!bInAir)
	{
		return FClipEntry{Motion.bPlantLeft != bSwapFeet ? EMurimHeroClip::JogStopL : EMurimHeroClip::JogStopR};
	}
	const double Stride = LastStride01; // As she was drawn last
	const bool bLeftStrikes = Stride < GStillLanding || Stride >= 0.5 + GStillLanding;
	const double Since = FMath::Frac(Stride - (bLeftStrikes ? 0.0 : 0.5) + 0.5) - 0.5; // Of that foot's strike
	const int32 Side = bLeftStrikes ? 0 : 1;
	if (Since >= GAllButStruck || (StrikesThisFrame(Side) && LastStance.AtCm[Side].X >= GLeftBehindCm))
	{
		return FClipEntry{bLeftStrikes ? EMurimHeroClip::JogStopL : EMurimHeroClip::JogStopR};
	}
	const double JogSec = Clips.Fact(EMurimHeroClip::Jog).DurationSec;
	return FClipEntry{bLeftStrikes ? EMurimHeroClip::JogStopAirL : EMurimHeroClip::JogStopAirR,
	                  FMath::Max(0.0, (Since - GAirStopFrom) * JogSec)};
}

int32 FMurimHeroAnimDirector::FootOfWeight() const
{
	if (LastStance.bStands[0] || LastStance.bStands[1])
	{
		const bool bBoth = LastStance.bStands[0] && LastStance.bStands[1];
		return bBoth ? (LastStance.AtCm[0].X >= LastStance.AtCm[1].X ? 0 : 1) : LastStance.bStands[0] ? 0 : 1;
	}
	const auto Left = [this](int32 Side) { return Score.Feet[Side].bPlant ? 0.0 : Score.Feet[Side].SecToStrike; };
	return Left(0) <= Left(1) ? 0 : 1;
}

/** How far into the first contact of a clip its foot is as far behind her as this one is now. Below zero, it never is.
 */
double FMurimHeroAnimDirector::StandingSince(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, int32 Side) const
{
	const FMurimHeroClipFact& Fact = Clips.Fact(Clip);
	if (!LastStance.bStands[Side] || !Clips.Has(Clip) || Fact.Planted[Side].IsEmpty())
	{
		return 0.0;
	}
	constexpr double LookSec = 1.0 / 120.0;
	const double MostSec = Fact.Planted[Side][0].End * Fact.DurationSec - GLeastDownSec;
	double Sec = 0.0;
	while (Sec + LookSec < MostSec &&
	       Clips.FeetOf(Clip).PrintAt(Side, Sec / Fact.DurationSec).BallCm.X > LastStance.AtCm[Side].X)
	{
		Sec += LookSec;
	}
	return Sec + LookSec < MostSec ? Sec : -1.0;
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
		Score.bComesToRest = !Motion.bStairs;
		IdleSec += Dt;
		PlayOnce(Clips, EMurimHeroClip::Idle, IdleSec, Dt);
		return;
	}
	if (Source != ESource::Stop)
	{
		const FClipEntry Entry = StopEntry(Clips, Motion);
		SetSource(ESource::Stop, Entry.Clip, GQuickHalfLifeSec);
		SourceSec = LastSourceSec = Entry.Sec;
		if (IsAirStop(Entry.Clip))
		{
			const int32 Side = Entry.Clip == EMurimHeroClip::JogStopAirL ? 1 : 0;
			const double Tail = JogTailSec(Clips.Fact(Entry.Clip), Side, 1.0);
			SourceSec = LastSourceSec = FMath::Max(Entry.Sec, Dt + Tail);
		}
	}
	PlayOnce(Clips, Lead, SourceSec, Dt);
}

/** The preceding swing strikes between frames, or has already lowered the foot into its last few centimetres. */
bool FMurimHeroAnimDirector::StrikesThisFrame(int32 Side) const
{
	const FMurimHeroFootPlan& Foot = Score.Feet[Side];
	const bool bLanding = Foot.SecToStrike < GLeastLeftSec && Foot.Swing > 0.95 && Foot.ArcCm < 3.0;
	return !Foot.bPlant && !Foot.bAir && (Foot.SecToStrike <= StepSec + UE_KINDA_SMALL_NUMBER || bLanding);
}

/** How far into its clip a pivot is when the movement model is done with it. The one of the jog runs on from there. */
double FMurimHeroAnimDirector::PivotSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip)
{
	return !Clips.Has(Clip) ? 0.0 : IsJogPivot(Clip) ? GJogPivotSec : Clips.Fact(Clip).DurationSec;
}

/** Join the end of the sprint's last contact only as long as the trailing leg can still reach it. */
double FMurimHeroAnimDirector::SprintPivotAheadSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip) const
{
	const int32 Side = EndsOnRight(Clip) ? 0 : 1;
	const FMurimHeroClipFact& Pivot = Clips.Fact(Clip);
	if (!LastStance.bStands[Side] || Pivot.Planted[Side].IsEmpty() || !Clips.Has(EMurimHeroClip::Sprint))
	{
		return 0.0;
	}
	const FMurimHeroStep& Step = Clips.FeetOf(EMurimHeroClip::Sprint).Steps[Side];
	const double LeftSec = (LastStance.AtCm[Side].X - LiftXCm(Step)) / FMath::Max(1.0, PivotEntrySpeed);
	const double LiftSec = Pivot.Planted[Side][0].End * Pivot.DurationSec;
	// When ahead, playback slows until the turn catches up. Leave just enough time at that rate to lift.
	return LeftSec >= LiftSec - StepSec ? 0.0 : LiftSec - GSlowestPivotRate * FMath::Max(0.0, LeftSec);
}

/** A braking clip can inherit only the part of the last stride that remains. */
double FMurimHeroAnimDirector::JogTailSec(const FMurimHeroClipFact& Fact, int32 Side, double Rate) const
{
	const FMurimHeroFootPlan& Last = Score.Feet[Side];
	if (!Last.WantsGround() || !LastStance.bStands[Side] || Fact.Planted[Side].IsEmpty())
	{
		return 0.0;
	}
	const double LiftSec = Fact.Planted[Side][0].End * Fact.DurationSec;
	return Last.SecToLift < LiftSec ? LiftSec - Rate * FMath::Max(0.0, Last.SecToLift) : 0.0;
}

/** With the plant foot further on its way than the clip begins with, she joins the clip that much later. */
double FMurimHeroAnimDirector::PivotAheadSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip) const
{
	if (!IsJogPivot(Clip))
	{
		return SprintPivotAheadSec(Clips, Clip);
	}
	const double Tail = JogTailSec(Clips.Fact(Clip), EndsOnRight(Clip) ? 0 : 1, GSlowestPivotRate);
	if (Tail > 0.0)
	{
		return Tail;
	}
	const double Ahead = FMath::Frac(LastStride01 - (EndsOnRight(Clip) ? 0.25 : 0.75) + 0.5) - 0.5;
	if (Ahead > GPlantIsOver)
	{
		return 0.0; // It has stood too long to turn on. It plants anew
	}
	const int32 Side = EndsOnRight(Clip) ? 1 : 0;
	const FMurimHeroClipFact& Fact = Clips.Fact(Clip);
	if ((LastStance.bStands[Side] || StrikesThisFrame(Side)) && !Fact.Planted[Side].IsEmpty())
	{
		// Keep a leading foot where it landed. One already under her needs the whole swing to get ahead again.
		return LastStance.AtCm[Side].X >= GLeftBehindCm ? Fact.Planted[Side][0].Start * Fact.DurationSec : 0.0;
	}
	// The clip plants a little sooner than the jog would.
	return FMath::Clamp(Ahead * Clips.Fact(EMurimHeroClip::Jog).DurationSec - GPlantsSoonerSec, 0.0,
	                    GMostPivotAheadSec);
}

EMurimHeroClip FMurimHeroAnimDirector::PivotFor(const FMurimHeroClipSet& Clips, EMurimHeroGait Gait,
                                                bool bLeftFoot) const
{
	const EMurimHeroClip Jogs = bLeftFoot ? EMurimHeroClip::JogPivotL : EMurimHeroClip::JogPivotR;
	const bool bJogs = PivotEntrySpeed < GFastStopSpeed && Gait == EMurimHeroGait::Jog && Clips.Has(Jogs);
	return bJogs ? Jogs : bLeftFoot ? EMurimHeroClip::PivotL : EMurimHeroClip::PivotR;
}

void FMurimHeroAnimDirector::ChoosePivot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const double At = Motion.PhaseAlpha * PivotSec(Clips, Lead);
	if (Source == ESource::Pivot && At < SourceSec - 0.15) // Turned back before the first pivot was over
	{
		HandOver(Clips, Motion);
		Source = ESource::Loop;
	}
	const bool bRunning = Source == ESource::Pivot;
	PivotEntrySpeed = bRunning ? PivotEntrySpeed : Motion.SpeedCmPerSec;
	// The start clip runs on well after she has reached speed. A reversal then needs a braking step.
	if (!bRunning && (Motion.SpeedCmPerSec < GSlowPivotSpeed || Motion.PhaseAlpha > 0.3))
	{
		ChooseStart(Clips, Motion, Dt);
		return;
	}
	// The torso can still lead the old way. Planting the left foot carries her round to the right.
	const double LeadDeg = FRotator::NormalizeAxis(Motion.TorsoYawDeg - Motion.FacingYawDeg);
	const bool bLeftFoot = Motion.PivotTurnSign != 0.0 ? Motion.PivotTurnSign > 0.0
	                       : FMath::Abs(LeadDeg) > 0.5 ? LeadDeg > 0.0
	                                                   : Motion.bPlantLeft;
	const EMurimHeroClip Clip = bRunning ? Lead : PivotFor(Clips, Motion.Gait, bLeftFoot);
	SetSource(ESource::Pivot, Clip, GQuickHalfLifeSec);
	if (!Clips.Has(Clip))
	{
		ChooseLoop(Clips, Motion, 1.0);
		return;
	}
	// The model may change its mind about the pivot. The clip hurries or lingers instead of jumping.
	const double Wanted = Motion.PhaseAlpha * PivotSec(Clips, Clip);
	SourceSec = Score.bNewSource ? Wanted + PivotAheadSec(Clips, Clip)
	                             : FMath::Clamp(Wanted, SourceSec - (1.0 - GSlowestPivotRate) * Dt, SourceSec + Dt);
	PlayOnce(Clips, Clip, SourceSec, Dt);
	RiseInJogPivot(Clips, Clip);
}

/** The clips brake from a sprint. From a jog there is less to catch, so she stays higher. */
void FMurimHeroAnimDirector::RiseInJogPivot(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip)
{
	if (PivotEntrySpeed < GFastStopSpeed && !IsJogPivot(Clip) && Clips.Has(EMurimHeroClip::Jog))
	{
		const double Now = Clips.FeetOf(Clip).HipsAt(Score.Samples[0].Time01);
		Score.SinkCm = -GJogPivotRise * FMath::Max(0.0, Clips.FeetOf(EMurimHeroClip::Jog).LowHipsCm - Now);
	}
}

bool FMurimHeroAnimDirector::PlayStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion,
                                       EMurimHeroClip Clip, bool bFromRest, double Dt)
{
	// The sprint key may follow the first one. Keep the step in progress up to the first strike.
	const bool bChanges =
	    Source == ESource::Start && Lead != Clip && Motion.Phase == EMurimHeroPhase::Start && SourceSec < GSameStartSec;
	if (!bFromRest && !bChanges && !(Source == ESource::Start && Lead == Clip))
	{
		return false;
	}
	const double Sec = bChanges ? SourceSec : 0.0;
	if (bFromRest)
	{
		bStartsFromRest = Source == ESource::Idle || Source == ESource::Shift;
	}
	SetSource(ESource::Start, Clip, GStartHalfLifeSec);
	SourceSec = FMath::Max(SourceSec, Sec);
	if (SourceSec >= Clips.Fact(Clip).DurationSec)
	{
		return false;
	}
	PlayOnce(Clips, Clip, SourceSec, Dt);
	EaseIntoStart(Clips, Motion);
	return true;
}

void FMurimHeroAnimDirector::ChooseStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const EMurimHeroClip Clip = StartFor(Motion.Gait);
	const bool bFromRest = Source != ESource::Start && Motion.SpeedCmPerSec < GSlowPivotSpeed;
	if (Clips.Has(Clip) && !Motion.bStairs && PlayStart(Clips, Motion, Clip, bFromRest, Dt))
	{
		return;
	}
	if (bFromRest && Source != ESource::Loop && Source != ESource::Stairs)
	{
		// A foot at rest stands under her, not a step ahead. Setting off from mid stance keeps the first step short.
		StrideTrim = GSetOffStride;
		TrimSec = 0.0;
	}
	HandOver(Clips, Motion);
	if (Motion.Phase == EMurimHeroPhase::Steady)
	{
		// Up to speed. If the start was cut off by another gait, that one comes in with the pace and not all at once.
		SetSource(ESource::Loop, EMurimHeroClip::Count, GStrideHalfLifeSec);
		ChooseLoop(Clips, Motion, 1.0);
		return;
	}
	SetSource(ESource::Loop, LoopFor(Motion.Gait), GStrideHalfLifeSec);
	Play(Clips, Motion, LoopFor(Motion.Gait), 1.0, 1.0);
}

/** A tap on the key is over before she has any speed. She leans into a start as she gains it, and into a tap less. */
void FMurimHeroAnimDirector::EaseIntoStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion)
{
	const double Share = FMath::SmoothStep(0.0, GFullLeanSpeed, Motion.SpeedCmPerSec);
	bStartsFromRest &= Share < 1.0;
	if (bStartsFromRest && Score.SampleCount == 1 && Clips.Has(EMurimHeroClip::Idle))
	{
		const double At = FMath::Frac(IdleSec / Clips.Fact(EMurimHeroClip::Idle).DurationSec);
		Score.Samples[0].UpperWeight = Share;
		Score.Add(EMurimHeroClip::Idle, At, At, 0.0, 1.0 - Share);
		Score.Samples[1].bNotArms = true; // They swing with the first step however short it is
	}
}

void FMurimHeroAnimDirector::ChooseSteady(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const bool bStairs = Motion.bStairs && Motion.TreadDepthCm > 0.0;
	if (Source == ESource::Start && !bStairs)
	{
		ChooseStart(Clips, Motion, Dt); // The clip runs on until it has become the loop
		return;
	}
	if (Source == ESource::Pivot && !bBrakingInPivot && IsJogPivot(Lead) && !bStairs &&
	    Motion.Gait == EMurimHeroGait::Jog && SourceSec < Clips.Fact(Lead).DurationSec)
	{
		PlayOnce(Clips, Lead, SourceSec, Dt); // And so does this one
		return;
	}
	HandOver(Clips, Motion);
	SetSource(bStairs ? ESource::Stairs : ESource::Loop,
	          bStairs ? StairFor(Motion.Gait, Motion.RiseCm > 0.0) : EMurimHeroClip::Count, GStrideHalfLifeSec);
	ChooseLoop(Clips, Motion, 1.0);
}

void FMurimHeroAnimDirector::Play(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip,
                                  double Weight, double UpperWeight)
{
	bByStride = true;
	Score.bOnTreads = Source == ESource::Stairs;
	if (Score.bNewSource) // The stride may have been set anew, as on a landing
	{
		LastStride01 = FMath::Frac(StrideOf(Motion) - Motion.StepsPerSec * 0.5 * StepSec);
	}
	Score.Add(Clips.Resolve(Clip), StrideOf(Motion), LastStride01, Weight, UpperWeight);
}

void FMurimHeroAnimDirector::FollowGait(double Gait)
{
	// The legs answer at once. Trunk and arms swing over to the other gait in the course of a step.
	const bool bFresh = Score.bNewSource || !bWasByStride;
	const double Most = StepSec / (Gait > 0.0 ? GUpperToSprintSec : GUpperChangeSec);
	UpperWay = bFresh ? Gait : FMath::Clamp(Gait, UpperWay - Most, UpperWay + Most);
	double Off = bFresh ? 0.0 : UpperGait - UpperWay;
	UpperGaitSpeed = bFresh ? 0.0 : UpperGaitSpeed;
	MurimHeroMath::DecaySpring(Off, UpperGaitSpeed, GUpperHalfLifeSec, StepSec);
	UpperGait = FMath::Clamp(UpperWay + Off, -1.0, 1.0);
}

void FMurimHeroAnimDirector::ChooseLoop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Weight)
{
	if (Source == ESource::Stairs)
	{
		Play(Clips, Motion, Lead, Weight, Weight);
		return;
	}
	if (Source != ESource::Loop)
	{
		Play(Clips, Motion, LoopFor(Motion.Gait), Weight, Weight);
		return;
	}
	const double Walk = Clips.Fact(EMurimHeroClip::Walk).SpeedCmPerSec;
	const double Jog = Clips.Fact(EMurimHeroClip::Jog).SpeedCmPerSec;
	const double Sprint = Clips.Fact(EMurimHeroClip::Sprint).SpeedCmPerSec;
	const bool bAll = Clips.Has(EMurimHeroClip::Walk) && Clips.Has(EMurimHeroClip::Jog) &&
	                  Clips.Has(EMurimHeroClip::Sprint) && Walk < Jog && Jog < Sprint;
	if (!bAll)
	{
		Play(Clips, Motion, LoopFor(Motion.Gait), Weight, Weight);
		return;
	}
	if (bWasByStride && !Score.bNewSource &&
	    FMath::Abs(Motion.SpeedCmPerSec - LastCmPerSec) > GKnockCmPerSec2 * StepSec)
	{
		Score.bNewSource = true;
		Score.BlendHalfLifeSec = GStrideHalfLifeSec;
	}
	const double Fast = FMath::Clamp((Motion.SpeedCmPerSec - Jog) / (Sprint - Jog), 0.0, 1.0);
	const double Slow = FMath::Clamp((Jog - Motion.SpeedCmPerSec) / (Jog - Walk), 0.0, 1.0);
	FollowGait(Fast - Slow);
	Play(Clips, Motion, EMurimHeroClip::Walk, Weight * Slow, Weight * FMath::Max(0.0, -UpperGait));
	Play(Clips, Motion, EMurimHeroClip::Jog, Weight * (1.0 - Slow - Fast), Weight * (1.0 - FMath::Abs(UpperGait)));
	Play(Clips, Motion, EMurimHeroClip::Sprint, Weight * Fast, Weight * FMath::Max(0.0, UpperGait));
}

void FMurimHeroAnimDirector::ChooseAir(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	HandOver(Clips, Motion);
	// A leap from a run is one clip from the push to the strike. A longer drop goes on into the fall.
	const bool bLeaps =
	    Source == ESource::Rise && IsLeap(Lead) && Clips.Has(Lead) && Motion.AirTimeSec < Clips.Fact(Lead).DurationSec;
	if (Motion.Phase == EMurimHeroPhase::Rise || (Motion.Phase == EMurimHeroPhase::Fall && bLeaps))
	{
		ChooseRise(Clips, Motion, Dt);
	}
	else if (Motion.Phase == EMurimHeroPhase::Fall)
	{
		SetSource(ESource::Fall, EMurimHeroClip::Fall, GRestHalfLifeSec);
		PlayOnce(Clips, EMurimHeroClip::Fall, FMath::Min(SourceSec, GFallStretchedSec), Dt); // Then she stays stretched
		Score.FallSec = SourceSec;
		Score.FallLife = MurimHeroMath::Ease((SourceSec - GFallLifeFromSec) / GFallLifeInSec);
	}
	else
	{
		ChooseLanding(Clips, Motion, Dt);
	}
}

void FMurimHeroAnimDirector::ChooseRise(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	// The foot that struck last pushes off. The model comes down on the next strike, which is the other one.
	const bool bOffLeft = (Motion.Stride01 > 0.0 && Motion.Stride01 <= 0.5) != bSwapFeet;
	const EMurimHeroClip Leap = bOffLeft ? EMurimHeroClip::JumpRunL : EMurimHeroClip::JumpRunR;
	const bool bRuns = Motion.SpeedCmPerSec > GRunJumpSpeed && !bHopping;
	const bool bLeaves = Source != ESource::Rise;
	const EMurimHeroClip Clip = !bLeaves ? Lead : bRuns ? Leap : EMurimHeroClip::JumpRiseStand;
	SetSource(ESource::Rise, Clip, GQuickHalfLifeSec);
	if (bLeaves && Clips.Has(Clip))
	{
		// The clip pushes off with one foot. From the other one her legs change places, which takes them longer.
		const FMurimHeroClipFeet& Feet = Clips.FeetOf(Clip);
		const double InClip = Feet.PrintAt(0, 0.5).BallCm.X - Feet.PrintAt(1, 0.5).BallCm.X;
		const double Now = LastStance.AtCm[0].X - LastStance.AtCm[1].X;
		Score.LegHalfLifeSec = InClip * Now < 0.0 ? GCrossingLegsSec : 0.0;
	}
	PlayOnce(Clips, Clip, Motion.AirTimeSec, Dt);
}

/** Whether she goes on from a landing with a clip that travels: a loop, or one that brakes. */
bool FMurimHeroAnimDirector::MovesOnLanding(const FMurimHeroMotion& Motion) const
{
	// A braking clip once begun carries her to a stand, though she is nearly at rest before the landing is over.
	const bool bBraking = Motion.bBrakes && Source == ESource::Stop;
	// Too slow for one, she ends the landing where she comes down, as after a jump from a stand. Not once she runs on.
	const bool bRunsOn = Source == ESource::Land && Lead != EMurimHeroClip::Land;
	const bool bLandsToStand = Motion.bBrakes && !bRunsOn && Motion.SpeedCmPerSec <= GStopClipSpeed;
	const bool bRuns = Motion.SpeedCmPerSec > GRunLandingSpeed && Motion.Gait != EMurimHeroGait::Idle && !bLandsToStand;
	return !bHopping && (bBraking || bRuns);
}

void FMurimHeroAnimDirector::ChooseLanding(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	const bool bMoving = MovesOnLanding(Motion);
	if (bMoving || !Clips.Has(EMurimHeroClip::Land))
	{
		const double Hardness = FMath::Clamp(Motion.LandSpeedCmPerSec / 330.0, 0.4, 1.8);
		Score.SinkCm = GLandSinkCm * Hardness * FMath::Sin(UE_DOUBLE_PI * FMath::Clamp(Motion.PhaseAlpha, 0.0, 1.0));
		const bool bMeetsGround = Score.Feet[0].bAir; // Still the plan of the last frame
		Score.SinksCmPerSec = bMeetsGround ? GFallsOnShare * FMath::Min(Motion.LandSpeedCmPerSec, GHardestFall) : 0.0;
	}
	// With no key held she comes down on a braking foot. The stride stands still then, and with it the loop.
	if (bMoving && Motion.bBrakes)
	{
		ChooseStop(Clips, Motion, Dt);
		return;
	}
	const bool bLeapt = Source == ESource::Rise && IsLeap(Lead); // It ends where the loop strikes
	if (bMoving && Source != ESource::Land && !bLeapt)
	{
		JoinOnLanding(Clips, Motion);
	}
	// Another gait in the middle of it brings another loop, which has to come in as gently.
	SetSource(ESource::Land, bMoving ? LoopFor(Motion.Gait) : EMurimHeroClip::Land, GQuickHalfLifeSec);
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
		Score.Samples[0].Weight = Score.Samples[0].UpperWeight = LandShare;
		Score.Add(EMurimHeroClip::Idle, 0.0, 0.0, 1.0 - LandShare, 1.0 - LandShare); // Where the clip ends as well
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
		Score.Add(Found, FMath::Frac(At), FMath::Frac(Earlier), 1.0, 1.0);
		return;
	}
	Score.Add(Found, FMath::Clamp(At, 0.0, 1.0), FMath::Clamp(Earlier, 0.0, 1.0), 1.0, 1.0);
	if (Earlier < 0.0 && At < 1.0)
	{
		Score.Samples[Score.SampleCount - 1].AheadTime01 = FMath::Min(At - Earlier, 1.0);
	}
}

void FMurimHeroAnimDirector::PlanByStride(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion)
{
	PlanLoopFoot(Clips, Motion, 0);
	PlanLoopFoot(Clips, Motion, 1);
}

void FMurimHeroAnimDirector::CarryOverTread(FContact& Contact, bool bStruck, double Since, double RealStrideCm) const
{
	// Entering a flight can halve the stride while one foot still carries her. At a walk it must reach
	// the other foot's strike. A turn or the short steps out of a run may still take it up sooner.
	Contact.bOverTreads = Score.bOnTreads || (!bStruck && Contact.bOverTreads);
	if (Contact.bOverTreads && Score.bWalks && !bTurning && SinceFastSec > GShortContactSec && Since < 0.5)
	{
		Contact.MostCm = FMath::Max(Contact.MostCm, Contact.RunCm + (0.5 - Since) * RealStrideCm);
	}
}

bool FMurimHeroAnimDirector::FollowContact(FContact& Contact, double Since, double Ground, double RealStrideCm,
                                           double MostCm) const
{
	const bool bStruck = !bWasByStride || Since < Contact.LastSince - 0.5;
	Contact.LastSince = Since;
	Contact.RunCm = bStruck ? Since * RealStrideCm : Contact.RunCm + StepCm;
	Contact.MostCm = bStruck ? MostCm : FMath::Min(Contact.MostCm, MostCm);
	CarryOverTread(Contact, bStruck, Since, RealStrideCm);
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

/** The ground one contact may cover. Coming down to a walk the body is still faster than the legs, so a foot leaves
 * sooner and does not draw the hips down. */
double FMurimHeroAnimDirector::MostContactCm(const FLoopStep& Step, double Stretch) const
{
	const double Slack = SinceFastSec < GShortContactSec ? GShortContact : GContactSlack;
	return Step.Count == 0 ? 1.0e6 : Step.GroundCm * FMath::Max(1.0, Stretch) * Slack;
}

/** AimFor already projects the current speed to the strike. Allow for the change still to come. */
double FMurimHeroAnimDirector::TreadAdjustmentCm(const FMurimHeroMotion& Motion, int32 Side, double StreetSpeed,
                                                 double LeftSec) const
{
	const double Ahead = FMath::Min(GFirstTreadSec, LeftSec);
	if (Score.bOnTreads && (Score.bWalks || Motion.RiseCm < 0.0))
	{
		// Street speed would send this foot a tread too far. On the first jogging step the
		// foot lands midway through the slowdown. Walk and sprint need the full correction.
		const double OnStairs = Motion.TreadDepthCm * Motion.TreadsPerStep * Motion.StepsPerSec;
		const double Share = Motion.Gait == EMurimHeroGait::Jog ? 0.5 : 1.0;
		return -Ahead * FMath::Max(0.0, Motion.SpeedCmPerSec - OnStairs) * Share;
	}
	if (Score.bWalks && Contacts[Side].bOverTreads && !bTurning && Motion.Phase == EMurimHeroPhase::Steady)
	{
		// The first step off the flight carries her through a longer stride as she speeds up again.
		return Ahead * FMath::Max(0.0, StreetSpeed - Motion.SpeedCmPerSec);
	}
	return 0.0;
}

void FMurimHeroAnimDirector::PlanLoopFoot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, int32 Side)
{
	const FLoopStep Step = MixSteps(Clips, Side);
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	Plan = FMurimHeroFootPlan{};
	Plan.YawDeg = Step.YawDeg;
	const double ModelPerSec = FMath::Max(Motion.StepsPerSec * 0.5, 0.6);
	const double StridesPerSec = FMath::Max(
	    ModelPerSec * Hurry + (Source == ESource::Loop && Motion.Gait == EMurimHeroGait::Walk ? TrimPerSec : 0.0),
	    0.4); // As the clips really run now
	const double RealStride =
	    Motion.StepLengthCm > 1.0 ? Motion.StepLengthCm * 2.0 : Motion.SpeedCmPerSec / ModelPerSec;
	const double Stretch = Step.TravelCm > 1.0 ? FMath::Clamp(RealStride / Step.TravelCm, 0.15, 1.5) : 1.0;
	const double Since = PhaseSince(StrideOf(Motion), Step.Strike);
	// Signed: a stop may set a barely lifted foot back down.
	const double Moved = FMath::Frac(StrideOf(Motion) - LastStride01 + 0.5) - 0.5;
	Plan.bPlant = FollowContact(Contacts[Side], Since, Step.Ground, RealStride, MostContactCm(Step, Stretch));
	const double PerStride = Motion.SpeedCmPerSec / StridesPerSec;
	// An obstacle can slow the body to a walk before the last long stride
	// has ended. Do not multiply a walking strike by that entire stride.
	const double ForwardCm = Step.PrintCm.X * Stretch;
	const double ReachCm = FMath::Max(Step.PrintCm.X, GStrikeReachCm);
	Plan.PrintCm = FVector2D(Score.bOnTreads ? ForwardCm : FMath::Min(ForwardCm, ReachCm), Step.PrintCm.Y);
	Reaches[Side].BackCm = Step.Ground * RealStride - Plan.PrintCm.X;
	Reaches[Side].FrontCm = Plan.PrintCm.X;
	Reaches[Side].AsideCm = Plan.PrintCm.Y;
	if (Plan.bPlant)
	{
		Reaches[Side].ShortCm = 0.0;
		Plan.PrintCm.X -= Since * (Hurry > 1.0 || Source != ESource::Loop ? RealStride : PerStride);
		for (int32 Index = 0; Index < Step.Count; ++Index)
		{
			Plan.RollCm +=
			    ReadCurve(Step.Steps[Index]->StandRollCm, Since / FMath::Max(Step.Ground, 0.05)) * Step.Shares[Index];
		}
		Plan.SecToLift =
		    FMath::Min((Step.Ground - Since) / StridesPerSec,
		               (Contacts[Side].MostCm - Contacts[Side].RunCm) / FMath::Max(Motion.SpeedCmPerSec, 1.0));
		return;
	}
	// A step that has to come sooner is a shorter one. It lands nearer to where she will be.
	FReach& Reach = Reaches[Side];
	Reach.ShortCm = FMath::Max(bWasByStride && Moved >= 0.0 ? Reach.ShortCm : 0.0,
	                           GShortStep * Plan.PrintCm.X * (Hurry - 1.0) / (GMostHurry - 1.0));
	Plan.SecToStrike = (1.0 - Since) / StridesPerSec;
	Plan.ThroughCm = Score.bWalks || Score.bOnTreads ? 0.0 : Step.Ground * RealStride;
	Plan.PrintCm.X -= Reach.ShortCm;
	Plan.PrintCm.X += TreadAdjustmentCm(Motion, Side, Step.TravelCm * StridesPerSec, Plan.SecToStrike);
	ReadLoopSwing(Side, Step, Since, Moved);
}

void FMurimHeroAnimDirector::ReadLoopSwing(int32 Side, const FLoopStep& Step, double Since, double Moved)
{
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const double Ground = Contacts[Side].LiftAt;
	const double Alpha = (Since - Ground) / FMath::Max(1.0 - Ground, 0.05);
	const double Earlier = FMath::Clamp(Alpha - Moved / FMath::Max(1.0 - Ground, 0.05), 0.0, 1.0);
	for (int32 Index = 0; Index < Step.Count; ++Index)
	{
		const double Share = Step.Shares[Index];
		Plan.Swing += ReadCurve(Step.Steps[Index]->Reach, Alpha) * Share;
		Plan.EarlierSwing += ReadCurve(Step.Steps[Index]->Reach, Earlier) * Share;
		Plan.ArcCm += ReadCurve(Step.Steps[Index]->ArcCm, Alpha) * Share;
		Plan.EarlierArcCm += ReadCurve(Step.Steps[Index]->ArcCm, Earlier) * Share;
		Plan.RollCm.Y += ReadCurve(Step.Steps[Index]->SwingRollCm, Alpha) * Share;
		Plan.AsideCm += ReadCurve(Step.Steps[Index]->AsideCm, Alpha) * Share;
		Plan.EarlierAsideCm += ReadCurve(Step.Steps[Index]->AsideCm, Earlier) * Share;
		Plan.AsideDeg += ReadCurve(Step.Steps[Index]->AsideDeg, Alpha) * Share;
		Plan.EarlierAsideDeg += ReadCurve(Step.Steps[Index]->AsideDeg, Earlier) * Share;
	}
}

void FMurimHeroAnimDirector::PlanByClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt)
{
	PlanClipFoot(Clips, 0, Dt);
	PlanClipFoot(Clips, 1, Dt);
	const bool bAir = Source == ESource::Rise || Source == ESource::Fall;
	Score.Feet[0].bAir = bAir;
	Score.Feet[1].bAir = bAir;
	if (Source == ESource::Pivot && Motion.BrakeLeftSec > 0.0)
	{
		// Land the braking foot ahead of the hip at the end of the brake.
		// The remaining distance falls with the square of the time left.
		FMurimHeroFootPlan& Plant = Score.Feet[EndsOnRight(Lead) ? 1 : 0];
		const double AfterSec = Motion.BrakeLeftSec - Plant.SecToStrike;
		if (!Plant.bPlant && AfterSec > 0.0)
		{
			constexpr double AheadCm = 6.0;
			const double TravelCm = 0.5 * Motion.SpeedCmPerSec * FMath::Square(AfterSec) / Motion.BrakeLeftSec;
			Plant.PrintCm.X = FMath::Max(Plant.PrintCm.X, FMath::Min(TravelCm + AheadCm, GStrikeReachCm));
		}
	}
}

/** From rest the foot starts under her. At speed it can trail no further than it does in a steady stride. */
double FMurimHeroAnimDirector::RoomToLift(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span) const
{
	double Back = Clips.FeetOf(Clips.Resolve(Lead)).PrintAt(Side, Span.End).BallCm.X;
	const EMurimHeroClip Loop = Lead == EMurimHeroClip::SprintStart ? EMurimHeroClip::Sprint : EMurimHeroClip::Jog;
	const FMurimHeroStep& Step = Clips.FeetOf(Loop).Steps[Side];
	if (Step.TravelCm > 0.0)
	{
		Back = FMath::Max(Back, LiftXCm(Step));
	}
	return LastStance.AtCm[Side].X - Back + GLeftBehindCm;
}

/** Release an outgoing support before it trails the start or crosses the new support in a pivot. */
bool FMurimHeroAnimDirector::IsLeftBehind(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span) const
{
	if (Score.bNewSource || !Span.bPlanted || Span.End >= 1.0 || !LastStance.bStands[Side])
	{
		return false;
	}
	if (Source == ESource::Pivot && Side == (EndsOnRight(Lead) ? 1 : 0) && LastStance.bStands[1 - Side] &&
	    Span.Start > 0.0)
	{
		// On a re-aim the second plant can already carry her when the
		// first ankle would be wound across the opposite leg.
		const FVector2D& At = LastStance.AtCm[Side];
		return (Side == 0 ? -At.Y : At.Y) < 1.5;
	}
	return Source == ESource::Start && RoomToLift(Clips, Side, Span) < 0.0;
}

bool FMurimHeroAnimDirector::EndsSoon(const FClipSpan& Span, double StandSec) const
{
	// The jog start's right push is shorter than a regular contact.
	const double LeastSec = Lead == EMurimHeroClip::JogStart ? 0.10 : GShortestStandSec;
	return Span.bPlanted && Span.End < 1.0 && StandSec < LeastSec;
}

/** The clip begins with this foot on the ground and it is still in the air. Then it has to come down first. */
bool FMurimHeroAnimDirector::ComesDown(int32 Side, const FClipSpan& Span, double Time01, double DurationSec)
{
	if (Score.bNewSource)
	{
		const FMurimHeroFootPlan& Last = Score.Feet[Side];
		const bool bInAir = !LastStance.bStands[Side] && Span.bPlanted && Source != ESource::Land;
		const double StandSec = (Span.End - Time01) * DurationSec;
		const bool bStaysUp = EndsSoon(Span, StandSec) && !StrikesForAMoment(Side, StandSec);
		// A stop begins one frame after the previous plan measured the time to strike.
		const double Elapsed = Source == ESource::Stop ? StepSec : 0.0;
		double Sec = Last.bPlant ? 0.0 : FMath::Clamp(Last.SecToStrike - Elapsed, 0.0, GComesDownSec);
		DownFrom[Side] = Time01;
		// The preceding swing can still be several frames short of its strike when she begins to brake.
		double Soon = Source == ESource::Stop || Source == ESource::Pivot ? 0.0 : GLeastDownSec;
		if (LastStance.LiftCm[Side] > GIsUpCm)
		{
			// However the last clip had it, a foot up there takes its time to the ground.
			Sec = FMath::Max(Sec,
			                 FMath::Clamp(LastStance.LiftCm[Side] / GComesDownCmPerSec, GLeastDownSec, GComesDownSec));
			Soon = 0.0;
		}
		DownBy[Side] = bInAir && !bStaysUp && Sec > Soon ? Time01 + Sec / DurationSec : 0.0;
	}
	DownBy[Side] = Time01 < DownBy[Side] ? DownBy[Side] : 0.0;
	return DownBy[Side] > 0.0;
}

/** All but down as a braking clip begins, it strikes and carries her, however short its contact is in there. */
bool FMurimHeroAnimDirector::StrikesForAMoment(int32 Side, double StandSec) const
{
	const FMurimHeroFootPlan& Last = Score.Feet[Side];
	return (Source == ESource::Pivot || Source == ESource::Stop) && !Last.bPlant && !Last.bAir &&
	       Last.SecToStrike < GLeastDownSec && StandSec - Last.SecToStrike > GLeastDownSec;
}

/** A stop in the air and a reversal begin with the end of the jog's last contact. It is over when her leg runs out. */
bool FMurimHeroAnimDirector::IsLastOfJog(int32 Side, const FClipSpan& Span) const
{
	return (IsAirStop(Lead) || IsJogPivot(Lead)) && Span.bPlanted && Span.Start <= 0.0;
}

FClipSpan FMurimHeroAnimDirector::SpanFor(const FMurimHeroClipSet& Clips, const FMurimHeroClipFact& Fact, int32 Side,
                                          double Time01)
{
	const FClipSpan Span = SpanAt(Fact.Planted[Side], Time01);
	if (Score.bNewSource)
	{
		// The times belong to this clip, even while a foot is coming down from the previous one.
		const bool bSwinging = !Score.Feet[Side].bPlant && !Score.Feet[Side].bAir;
		const double StandSec = (Span.End - Time01) * Fact.DurationSec;
		SkipFrom[Side] = Time01;
		const bool bStriking =
		    (IsLastOfJog(Side, Span) && StrikesThisFrame(Side)) || (Span.bPlanted && StrikesForAMoment(Side, StandSec));
		SkipUntil[Side] = bSwinging && EndsSoon(Span, StandSec) && !bStriking ? Span.End : 0.0;
	}
	if (ComesDown(Side, Span, Time01, Fact.DurationSec))
	{
		return FClipSpan{false, DownFrom[Side], DownBy[Side]};
	}
	if (SkipUntil[Side] <= Time01 && IsLeftBehind(Clips, Side, Span))
	{
		SkipFrom[Side] = Time01;
		SkipUntil[Side] = Span.End;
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

/** How long a foot still stands in a clip. At a start it goes by the way the body has yet to come. */
double FMurimHeroAnimDirector::ClipStandsFor(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span,
                                             double ByClipSec) const
{
	if (Source != ESource::Start || Span.End >= 1.0 || !LastStance.bStands[Side])
	{
		return ByClipSec;
	}
	const double Room = RoomToLift(Clips, Side, Span);
	return FMath::Clamp(Room / FMath::Max(StepCm / StepSec, 1.0), 0.0, ByClipSec);
}

/** Nothing in the clip lifts this foot, or she stops without a clip for it. */
bool FMurimHeroAnimDirector::StandsThrough(const FMurimHeroClipFact& Fact, int32 Side) const
{
	return Source == ESource::Idle || Source == ESource::Shift || Score.bComesToRest || Fact.Planted[Side].IsEmpty();
}

/** Turning before full sprint, the catching foot lands closer so she can still turn over it. */
void FMurimHeroAnimDirector::AimPivotFoot(int32 Side, const FClipSpan& Span, const FMurimHeroClipFact& Fact)
{
	if (Source != ESource::Pivot)
	{
		return;
	}
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const bool bBrakes = Side == (EndsOnRight(Lead) ? 1 : 0);
	if (!IsJogPivot(Lead) && bBrakes)
	{
		Plan.PrintCm *= FMath::Clamp(PivotEntrySpeed / FMath::Max(1.0, Fact.SpeedCmPerSec), 0.5, 1.0);
	}
	// The capture has already turned when the braking foot strikes.
	// In play the hips can still be square or the player may turn back.
	// Plant close to the axis of the turn and let the heel come around.
	Plan.YawDeg *= 0.4;
	if (bBrakes && !Span.bPlanted && Span.End < 1.0)
	{
		Plan.PrintCm.X *= 0.65;
		Plan.PrintCm.Y *= 0.10;
	}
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
	const bool bRests = StandsThrough(Fact, Side);
	const FClipSpan Span = bRests ? FClipSpan{true, 0.0, 1.0} : SpanFor(Clips, Fact, Side, Time01);
	Plan = FMurimHeroFootPlan{};
	Plan.bPlant = Span.bPlanted;
	Plan.bOwnSteps = bRests || Clip == EMurimHeroClip::Idle;
	// The body stops as fast wherever in the stride it began to. So this foot goes for where it stands in the end.
	Plan.bForRest = !Span.bPlanted && Source == ESource::Stop &&
	                (IsAirStop(Lead) || SpanAt(Fact.Planted[Side], FMath::Min(1.0, Span.End + 1.0e-6)).End >= 1.0);
	const double Aim = Span.bPlanted ? Time01 : Plan.bForRest ? 1.0 : Span.End;
	const FMurimHeroPrint Print = Feet.PrintAt(Side, Aim);
	Plan.PrintCm = FVector2D(Print.BallCm.X, Print.BallCm.Y);
	Plan.YawDeg = Print.YawDeg;
	AimPivotFoot(Side, Span, Fact);
	if (Span.bPlanted)
	{
		// A resting clip has no travel of its own, so its feet aim for where the hero comes to rest.
		Plan.SecToStrike = bRests ? GRestAimSec : 0.0;
		Plan.SecToLift =
		    ClipStandsFor(Clips, Side, Span, bRests ? GRestStaySec : (Span.End - Time01) * Fact.DurationSec);
		return;
	}
	PlanClipSwing(Clips, Side, Span, Dt);
}

/** On an early push the clip is still flat on the ground. Clear the floor before swinging round. */
void FMurimHeroAnimDirector::LiftEarly(int32 Side, double Start, double Time01, double DurationSec)
{
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const double End = SkipUntil[Side] + 0.10 / DurationSec;
	const auto Lift = [&](double At)
	{ return 7.0 * FMath::Sin(UE_DOUBLE_PI * FMath::Clamp((At - Start) / (End - Start), 0.0, 1.0)); };
	Plan.ArcCm = FMath::Max(Plan.ArcCm, Lift(Time01));
	Plan.EarlierArcCm = FMath::Max(Plan.EarlierArcCm, Lift(LastSourceSec / DurationSec));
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
		if (Source == ESource::Pivot && Span.Start < SkipUntil[Side])
		{
			LiftEarly(Side, Span.Start, Time01, Fact.DurationSec);
		}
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
	if ((Lead == EMurimHeroClip::JogStart || Lead == EMurimHeroClip::SprintStart) && Dt > 0.0 && StepCm > 0.0)
	{
		// The body has already taken one step when the clip starts. Project the rest of the linear ramp
		// and the distance at full speed after it, beyond the constant velocity AimFor already uses.
		const double Speed = StepCm / Dt;
		const double Rate = Speed / (SourceSec + Dt);
		const double Gain = FMath::Max(0.0, Fact.SpeedCmPerSec - Speed);
		const double RampSec = FMath::Min(Gain / Rate, Plan.SecToStrike);
		Plan.PrintCm.X += Rate * RampSec * (Plan.SecToStrike - 0.5 * RampSec);
	}
	if (Span.Start < SkipUntil[Side])
	{
		Plan.ArcCm = GSkippedArcCm * FMath::Sin(UE_DOUBLE_PI * Alpha); // The clip has this foot on the ground
		Plan.EarlierArcCm = GSkippedArcCm * FMath::Sin(UE_DOUBLE_PI * FMath::Max(0.0, Earlier));
		return;
	}
	const double To = Feet.PrintAt(Side, Span.End).BallCm.Z;
	// A clip may begin with this foot high in the air. Only a lift-off within the clip is ground to measure from.
	const double From = Span.Start > 0.0 ? Feet.PrintAt(Side, Span.Start).BallCm.Z : To;
	// Clear the standing leg through the turn. A foot already coming
	// down from the previous clip has no time for another lift.
	const double Time = Length * Fact.DurationSec;
	const double Height = Source == ESource::Pivot ? 9.0 * MurimHeroMath::Ease((Time - GComesDownSec) / 0.10) : 0.0;
	const auto ArcAt = [&](double Share)
	{
		const double At = Span.Start + Share * Length;
		const double Clear = Height > 0.0 ? Height * FMath::Sin(UE_DOUBLE_PI * Share) : 0.0;
		return FMath::Max(Clear, Feet.PrintAt(Side, At).BallCm.Z - FMath::Lerp(From, To, Share));
	};
	Plan.ArcCm = ArcAt(Alpha);
	Plan.EarlierArcCm = ArcAt(FMath::Max(0.0, Earlier));
}

void FMurimHeroAnimDirector::SwingIntoLoop(const FMurimHeroClipSet& Clips, int32 Side, double LiftSec, double Dt)
{
	// The clip becomes the loop while this foot is still in the air. It lands on the loop's next strike.
	FMurimHeroFootPlan& Plan = Score.Feet[Side];
	const EMurimHeroClip Loop = Clips.Resolve(
	    Lead == EMurimHeroClip::JogStart || IsJogPivot(Lead) ? EMurimHeroClip::Jog : EMurimHeroClip::Sprint);
	if (Loop == EMurimHeroClip::Count)
	{
		return;
	}
	const FMurimHeroStep& Step = Clips.FeetOf(Loop).Steps[Side];
	const double Joined = EndsOnRight(Lead) ? 0.5 : 0.0;
	const double Duration = Clips.Fact(Lead).DurationSec;
	const double StrikeSec = Duration + FMath::Frac(Step.Strike - Joined) * Clips.Fact(Loop).DurationSec;
	const double Length = FMath::Max(StrikeSec - LiftSec, 0.05);
	const double Alpha = (SourceSec - LiftSec) / Length;
	Plan.PrintCm = FVector2D(Step.StrikeCm.X, Step.StrikeCm.Y);
	Plan.YawDeg = Step.StrikeYawDeg;
	Plan.Swing = MurimHeroMath::Ease(Alpha);
	Plan.EarlierSwing = MurimHeroMath::Ease(Alpha - Dt / Length);
	Plan.SecToStrike = StrikeSec - SourceSec;
	// The sprint resumes at this strike. AimFor uses the speed now, so include the rest of the linear ramp.
	const bool bDrivesOff = Source == ESource::Pivot && Loop == EMurimHeroClip::Sprint && StrikeSec == Duration;
	if (bDrivesOff && Plan.SecToStrike > 0.0 && Dt > 0.0)
	{
		const double Gain = FMath::Max(Clips.Fact(Loop).SpeedCmPerSec - StepCm / Dt, 0.0);
		Plan.PrintCm.X += 0.5 * Gain * Plan.SecToStrike;
	}
	const FMurimHeroClipFeet& Feet = Clips.FeetOf(Lead);
	Plan.ArcCm = FMath::Max(0.0, Feet.PrintAt(Side, SourceSec / Duration).BallCm.Z);
	Plan.EarlierArcCm = FMath::Max(0.0, Feet.PrintAt(Side, FMath::Max(0.0, SourceSec - Dt) / Duration).BallCm.Z);
}
