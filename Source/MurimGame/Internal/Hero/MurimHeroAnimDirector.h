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
	double UpperWeight = 0.0; // Of the spine and all it carries. The trunk goes over to another gait after the legs
	double AheadTime01 = 0.0; // In a clip that begins now: as far ahead as EarlierTime01 would lie before its start
	bool bNotArms = false;    // These stay with the clips before this one
};

/** What the clips want from one foot this frame. */
struct FMurimHeroFootPlan
{
	bool bPlant = true;
	bool bAir = false;
	bool bOwnSteps = false; // No clip says when this foot steps. It does so when it has to
	bool bForRest = false;  // Its place is seen from where she comes to rest, not from where she is when it strikes
	double Swing = 0.0;     // Progress to the next strike, now and one step ago
	double EarlierSwing = 0.0;
	double ArcCm = 0.0;
	double EarlierArcCm = 0.0; // One step ago by the same plan, so that a new one can take over at the speed it finds
	FVector2D AsideCm = FVector2D::ZeroVector; // Off the straight way there, X ahead, now and one step ago
	FVector2D EarlierAsideCm = FVector2D::ZeroVector;
	FVector2D RollCm = FVector2D::ZeroVector; // Of the sole, ahead of the place where it stands and over it
	double AsideDeg = 0.0;
	double EarlierAsideDeg = 0.0;
	double SecToStrike = 0.0;
	double SecToLift = 0.0;                    // Left of this contact
	double ThroughCm = 0.0;                    // A whole swing of a run, from where the foot leaves her to its strike
	FVector2D PrintCm = FVector2D::ZeroVector; // From the hero, X ahead. At the strike in a swing, now when planted
	double YawDeg = 0.0;                       // From the way the hero faces

	bool WantsGround() const
	{
		return bPlant && !bAir;
	}
};

/** The clips and foot plans for one frame. Fixed size, so nothing is allocated while the hero moves. */
struct MURIMGAME_API FMurimHeroScore
{
	static constexpr int32 MaxSamples = 4;

	FMurimHeroSample Samples[MaxSamples];
	int32 SampleCount = 0;
	bool bNewSource = false; // The clips changed in kind, so the poser carries the old pose over
	double BlendHalfLifeSec = 0.05;
	double LegHalfLifeSec = 0.0; // The same for the legs, where they have further to go than the rest of her
	double FallLife = 0.0;       // How far a long fall has the limbs working for balance
	double FallSec = 0.0;
	double SinkCm = 0.0;        // Knees taking the weight of a landing on the move
	double SinksCmPerSec = 0.0; // As she meets the ground: what the hips still have of the fall
	double LeadShare = 1.0;     // Of the torso's lead. Clips that turn her carry their own
	bool bLeans = false;        // She may lean into a curve. Not in the air, on treads or where the clip turns her
	bool bPaces = false;        // The loops play. They are cut for an even pace and know nothing of a change
	bool bStarts = false;       // The clip of a start plays
	bool bStanding = false;
	bool bOnTreads = false; // The clips climb or go down
	bool bWalks = false;
	bool bTurning = false;     // Through a corner and the steps that bring the feet under her again
	bool bTurnsOnBall = false; // The clip turns its standing foot along with the hips
	bool bMayLag = false;      // The hips may lag behind the body in a turn
	bool bSprints = false;     // Or goes round out of a sprint, with the whole body
	bool bComesToRest = false; // She stops within her own step. The foot behind her need not wait until she stands
	FMurimHeroFootPlan Feet[2];

	void Add(EMurimHeroClip Clip, double Time01, double EarlierTime01, double Weight, double UpperWeight);
};

/** Where the feet stand, from the hero: X ahead of her, Y to her right. */
struct FMurimHeroStance
{
	FVector2D AtCm[2] = {FVector2D::ZeroVector, FVector2D::ZeroVector};
	bool bStands[2] = {false, false};
	double LiftCm[2] = {0.0, 0.0}; // Of a foot on its way, over the place it is above
};

/** The planted window around a time, or the gap between two windows. */
struct FClipSpan
{
	bool bPlanted = false;
	double Start = 0.0;
	double End = 1.0;
};

/** Chooses clips from the motion. Loops follow Stride01, everything else follows the phase. Game thread only. */
class MURIMGAME_API FMurimHeroAnimDirector
{
public:
	void Reset();
	/** bHop: in the air over a piece of furniture on the way off it, however fast the body is carried. */
	const FMurimHeroScore& Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt,
	                            bool bHop = false, const FMurimHeroStance& Stance = FMurimHeroStance{});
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
		bool bOverTreads = false;
	};

	void Choose(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseIdle(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void Play(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip, double Weight,
	          double UpperWeight);
	void FollowGait(double Gait);
	void ChooseLoop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Weight);
	void ChooseAir(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseRise(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseLanding(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	bool MovesOnLanding(const FMurimHeroMotion& Motion) const;
	/** She has caught her weight a quarter of a second into a stop. The clip then rises sooner than it was captured. */
	double StopPace() const;
	/** A clip and how far into it she begins. */
	struct FClipEntry
	{
		EMurimHeroClip Clip = EMurimHeroClip::Count;
		double Sec = 0.0;
	};
	FClipEntry SprintStopEntry(const FMurimHeroClipSet& Clips) const;
	FClipEntry StopEntry(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion) const;
	void ChooseStop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	bool StrikesThisFrame(int32 Side) const;
	/** The foot that carries her now, or the next one to do so. */
	int32 FootOfWeight() const;
	double StandingSince(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, int32 Side) const;
	/** Joins the loops at this place in their stride, whatever the movement model says. */
	void JoinStrideAt(double Phase01, const FMurimHeroMotion& Motion);
	void JoinOnLanding(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	bool StrikesForAMoment(int32 Side, double StandSec) const;
	static double PivotSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip);
	double PivotAheadSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip) const;
	double JogTailSec(const FMurimHeroClipFact& Fact, int32 Side, double Rate) const;
	double SprintPivotAheadSec(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip) const;
	EMurimHeroClip PivotFor(const FMurimHeroClipSet& Clips, EMurimHeroGait Gait, bool bLeftFoot) const;
	void ChoosePivot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void RiseInJogPivot(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip);
	void ChooseSteady(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	bool PlayStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip, bool bFromRest,
	               double Dt);
	void ChooseStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void EaseIntoStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	bool WatchTurn(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	/** Plays a clip that is not driven by the stride. */
	void PlayOnce(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, double Sec, double Dt);
	void PlayLanding(const FMurimHeroClipSet& Clips, double Dt);
	/** Joins the loop on the foot the last clip ended on, whichever half of the stride the movement model is in. */
	double PhaseOfClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion) const;
	void HandOver(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	void FadeTrim(const FMurimHeroMotion& Motion, double Dt);
	double StandsFor(const FMurimHeroMotion& Motion, const FVector2D& AtCm, int32 Side, double Dt) const;
	/** In a turn the body leaves a standing foot sooner than the stride does. Then the next step comes sooner. */
	void WatchTurning(const FMurimHeroMotion& Motion, const FMurimHeroStance& Stance, double Dt);
	double HurryForFeet(const FMurimHeroMotion& Motion, const FMurimHeroStance& Stance, double Dt) const;
	void RunAhead(double StepsPerSec, double Dt);
	void HurryStride(double WalkSpeed, const FMurimHeroMotion& Motion, const FMurimHeroStance& Stance, double Dt);
	double StrideOf(const FMurimHeroMotion& Motion) const;
	void SetSource(ESource NewSource, EMurimHeroClip NewLead, double HalfLifeSec);
	void FinishScore(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void PlanByStride(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	void PlanByClip(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	double MostContactCm(const FLoopStep& Step, double Stretch) const;
	void PlanLoopFoot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, int32 Side);
	void ReadLoopSwing(int32 Side, const FLoopStep& Step, double Since, double Moved);
	double TreadAdjustmentCm(const FMurimHeroMotion& Motion, int32 Side, double StreetSpeed, double LeftSec) const;
	FLoopStep MixSteps(const FMurimHeroClipSet& Clips, int32 Side) const;
	void LiftEarly(int32 Side, double Start, double Time01, double DurationSec);
	void PlanClipSwing(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span, double Dt);
	/** Whether the foot stands, this far after its strike. Ground is the share of the stride the clips keep it down. */
	void CarryOverTread(FContact& Contact, bool bStruck, double Since, double RealStrideCm) const;
	bool FollowContact(FContact& Contact, double Since, double Ground, double RealStrideCm, double MostCm) const;
	void SwingIntoLoop(const FMurimHeroClipSet& Clips, int32 Side, double LiftSec, double Dt);
	/** A foot still in the air when a clip begins does not come down for a contact that is nearly over. */
	bool IsLeftBehind(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span) const;
	bool EndsSoon(const FClipSpan& Span, double StandSec) const;
	bool IsLastOfJog(int32 Side, const FClipSpan& Span) const;
	bool ComesDown(int32 Side, const FClipSpan& Span, double Time01, double DurationSec);
	FClipSpan SpanFor(const FMurimHeroClipSet& Clips, const FMurimHeroClipFact& Fact, int32 Side, double Time01);
	double RoomToLift(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span) const;
	double ClipStandsFor(const FMurimHeroClipSet& Clips, int32 Side, const FClipSpan& Span, double ByClipSec) const;
	bool StandsThrough(const FMurimHeroClipFact& Fact, int32 Side) const;
	void AimPivotFoot(int32 Side, const FClipSpan& Span, const FMurimHeroClipFact& Fact);
	void PlanClipFoot(const FMurimHeroClipSet& Clips, int32 Side, double Dt);

	FMurimHeroScore Score;
	ESource Source = ESource::None;
	EMurimHeroClip Lead = EMurimHeroClip::Count;
	double SourceSec = 0.0;
	double LandShare = 1.0; // Of the landing clip, by the height she came from
	double LastSourceSec = 0.0;
	double SkipUntil[2] = {0.0, 0.0}; // Clip time before which a foot caught in mid swing stays in the air
	double DownFrom[2] = {0.0, 0.0};  // The same for a foot that was still in the air as the clip began
	double DownBy[2] = {0.0, 0.0};
	double SkipFrom[2] = {0.0, 0.0};
	double IdleSec = 0.0;
	double NextShiftSec = 0.0;
	double LastStride01 = 0.0;
	double LastCmPerSec = 0.0;
	double StepSec = 0.0;
	double StepCm = 0.0; // Ground covered in this step
	FContact Contacts[2];
	/** How far behind her a foot of these loops stands as it lifts, and how far to her right. */
	struct FReach
	{
		double BackCm = 0.0;
		double FrontCm = 1.0; // And ahead of her as it lands
		double AsideCm = 0.0;
		double ShortCm = 0.0; // How much sooner this swing comes down
	};
	FReach Reaches[2];
	FMurimHeroStance LastStance;
	double StopEntrySpeed = 0.0;
	bool bStartsFromRest = false;
	double LastFacingDeg = 0.0;
	double LastLeadDeg = 0.0;
	double PivotEntrySpeed = 0.0;
	bool bBrakingInPivot = false; // The pivot has not reached its support yet.
	double FastCmPerSec = 0.0; // Her speed, and for a while the one she had
	double StillFacingDeg = 0.0;
	double TrimSec = 0.0;   // Since the stride was last joined
	bool bSwapFeet = false; // The clips run half a stride from Stride01, after a start or pivot led by the other foot
	double SinceTurnSec = 1.0e6;
	bool bTurning = false; // Or a foot is still where a turn has left it
	double UpperGait =
	    0.0; // Of trunk and arms, from the walk at -1 past the jog to the sprint at 1. It follows the legs
	double UpperWay = 0.0; // The same without its ease
	double UpperGaitSpeed = 0.0;
	double SinceFastSec = 1.0e6; // Since she came down to the pace of a walk
	double Hurry = 1.0;          // How much faster than the model the stride runs just now
	double TrimPerSec = 0.0;     // How fast that goes back, as a share of a stride
	double StrideTrim = 0.0;     // What is left of a smaller difference. Fades within a few strides
	bool bHasLast = false;
	bool bByStride = false;
	bool bWasByStride = false;
	bool bHopping = false;
	FRandomStream Random{GSeed};

	static constexpr int32 GSeed = 30026; // Fixed, so every run shows the same idle
};
