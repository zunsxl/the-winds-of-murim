#pragma once

#include "CoreMinimal.h"
#include "Hero/MurimHeroAnimClips.h"
#include "Math/RandomStream.h"
#include "MurimHeroTypes.h"

/** One clip in the mix this frame. The earlier time lets a new clip start with its own speed. */
struct FMurimHeroSample
{
	EMurimHeroClip Clip = EMurimHeroClip::Count;
	double Time01 = 0.0;
	double EarlierTime01 = 0.0;
	double Weight = 0.0;
};

/** What the clips want from one foot this frame. */
struct FMurimHeroFootPlan
{
	bool bPlant = true;
	bool bAir = false;
	double Swing = 0.0; // Progress to the next strike, now and one step ago
	double EarlierSwing = 0.0;
	double ArcCm = 0.0;
	double SecToStrike = 0.0;
	double SecToLift = 0.0;                    // Left of this contact
	FVector2D PrintCm = FVector2D::ZeroVector; // From the hero, X ahead. At the strike in a swing, now when planted
	double YawDeg = 0.0;                       // From the way the hero faces

	bool WantsGround() const
	{
		return bPlant && !bAir;
	}
};

/** The clips and foot plans for one frame. Fixed size, so nothing is allocated while the hero moves. */
struct FMurimHeroScore
{
	static constexpr int32 MaxSamples = 4;

	FMurimHeroSample Samples[MaxSamples];
	int32 SampleCount = 0;
	bool bNewSource = false; // The clips changed in kind, so the poser carries the old pose over
	double BlendHalfLifeSec = 0.05;
	double FallLife = 0.0; // How far a long fall has the limbs working for balance
	double FallSec = 0.0;
	double SinkCm = 0.0;    // Knees taking the weight of a landing on the move
	double LeadShare = 1.0; // Of the torso's lead. Clips that turn her carry their own
	bool bStanding = false;
	FMurimHeroFootPlan Feet[2];

	void Add(EMurimHeroClip Clip, double Time01, double EarlierTime01, double Weight);
};

/** The planted window around a time, or the gap between two windows. */
struct FClipSpan
{
	bool bPlanted = false;
	double Start = 0.0;
	double End = 1.0;
};

/** Chooses clips from the motion. Loops follow Stride01, everything else follows the phase. Game thread only. */
class FMurimHeroAnimDirector
{
public:
	void Reset();
	/** bHop: in the air over a piece of furniture on the way off it, however fast the body is carried. */
	const FMurimHeroScore& Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt,
	                            bool bHop = false);
	const FMurimHeroScore& GetScore() const
	{
		return Score;
	}

private:
	enum class ESource : uint8
	{
		None,
		Idle,
		Shift,
		Loop,
		Stairs,
		Start,
		Stop,
		Pivot,
		Turn,
		Rise,
		Fall,
		Land
	};

	/** One foot of the loops in the mix, taken together. */
	struct FLoopStep
	{
		const FMurimHeroStep* Steps[FMurimHeroScore::MaxSamples] = {};
		double Shares[FMurimHeroScore::MaxSamples] = {};
		int32 Count = 0;
		double Strike = 0.0;
		double Ground = 0.0; // Share of the stride on the ground
		double TravelCm = 0.0;
		double GroundCm = 0.0; // Covered by one contact
		FVector PrintCm = FVector::ZeroVector;
		double YawDeg = 0.0;
	};

	/** One foot of a loop from strike to strike, so that a change of gait cannot put a lifted foot back down. */
	struct FContact
	{
		double RunCm = 0.0;   // Ground covered since the strike
		double MostCm = 0.0;  // What the clips let one contact cover, as it stood at the strike
		double LiftAt = -1.0; // Share of the stride at which the foot left the ground. Negative while it stands
		double LastSince = 0.0;
	};

	void Choose(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseIdle(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void Play(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip, double Weight);
	void ChooseLoop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Weight);
	void ChooseAir(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	/** She has caught her weight a quarter of a second into a stop. The clip then rises sooner than it was captured. */
	double StopPace() const;
	void ChooseStop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChoosePivot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseSteady(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	bool WatchTurn(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	/** Plays a clip that is not driven by the stride. */
	void PlayOnce(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, double Sec, double Dt);
	void PlayLanding(const FMurimHeroClipSet& Clips, double Dt);
	/** Joins the loop on the foot the last clip ended on, whichever half of the stride the movement model is in. */
	double PhaseOfClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion) const;
	void HandOver(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	void FadeTrim(const FMurimHeroMotion& Motion, double Dt);
	double StrideOf(const FMurimHeroMotion& Motion) const;
	void SetSource(ESource NewSource, EMurimHeroClip NewLead, double HalfLifeSec);
	void PlanByStride(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	void PlanByClip(const FMurimHeroClipSet& Clips, double Dt);
	void PlanLoopFoot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, int32 Side);
	FLoopStep MixSteps(const FMurimHeroClipSet& Clips, int32 Side) const;
	void PlanClipSwing(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span, double Dt);
	/** Whether the foot stands, this far after its strike. Ground is the share of the stride the clips keep it down. */
	bool FollowContact(FContact& Contact, double Since, double Ground, double RealStrideCm, double MostCm) const;
	void SwingIntoLoop(const FMurimHeroClipSet& Clips, int32 Side, double LiftSec, double Dt);
	/** A foot still in the air when a clip begins does not come down for a contact that is nearly over. */
	FClipSpan SpanFor(const FMurimHeroClipFact& Fact, int32 Side, double Time01);
	void PlanClipFoot(const FMurimHeroClipSet& Clips, int32 Side, double Dt);

	FMurimHeroScore Score;
	ESource Source = ESource::None;
	EMurimHeroClip Lead = EMurimHeroClip::Count;
	double SourceSec = 0.0;
	double LandShare = 1.0; // Of the landing clip, by the height she came from
	double LastSourceSec = 0.0;
	double SkipUntil[2] = {0.0, 0.0}; // Clip time before which a foot caught in mid swing stays in the air
	double SkipFrom[2] = {0.0, 0.0};
	double IdleSec = 0.0;
	double NextShiftSec = 0.0;
	double LastStride01 = 0.0;
	double StepSec = 0.0;
	double StepCm = 0.0; // Ground covered in this step
	FContact Contacts[2];
	double StopEntrySpeed = 0.0;
	double LastFacingDeg = 0.0;
	double StillFacingDeg = 0.0;
	double TrimSec = 0.0;    // Since the stride was last joined
	bool bSwapFeet = false;  // The clips run half a stride from Stride01, after a start or pivot led by the other foot
	double StrideTrim = 0.0; // What is left of a smaller difference. Fades within a few strides
	bool bHasLast = false;
	bool bByStride = false;
	bool bWasByStride = false;
	bool bHopping = false;
	FRandomStream Random{GSeed};

	static constexpr int32 GSeed = 30026; // Fixed, so every run shows the same idle
};
