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
	FVector2D PrintCm = FVector2D::ZeroVector; // From the hero, X ahead. At the strike in a swing, now when planted
	double YawDeg = 0.0;                       // From the way the hero faces
};

/** The clips and foot plans for one frame. Fixed size, so nothing is allocated while the hero moves. */
struct FMurimHeroScore
{
	static constexpr int32 MaxSamples = 4;

	FMurimHeroSample Samples[MaxSamples];
	int32 SampleCount = 0;
	bool bNewSource = false; // The clips changed in kind, so the poser carries the old pose over
	double BlendHalfLifeSec = 0.05;
	double SinkCm = 0.0;    // Knees taking the weight of a landing on the move
	double LeadShare = 1.0; // Of the torso's lead. Clips that turn her carry their own
	bool bStanding = false;
	FMurimHeroFootPlan Feet[2];

	void Add(EMurimHeroClip Clip, double Time01, double EarlierTime01, double Weight);
};

/** Chooses clips from the motion. Loops follow Stride01, everything else follows the phase. Game thread only. */
class FMurimHeroAnimDirector
{
public:
	void Reset();
	const FMurimHeroScore& Step(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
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

	void Choose(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseIdle(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void Play(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, EMurimHeroClip Clip, double Weight);
	void ChooseLoop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Weight);
	void ChooseAir(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseStop(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChoosePivot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseSteady(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void ChooseStart(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	bool WatchTurn(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	/** Plays a clip that is not driven by the stride. */
	void PlayOnce(const FMurimHeroClipSet& Clips, EMurimHeroClip Clip, double Sec, double Dt);
	/** Joins the loop on the foot the last clip ended on, whichever half of the stride the movement model is in. */
	void HandOver(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion);
	void FadeTrim(const FMurimHeroMotion& Motion, double Dt);
	double StrideOf(const FMurimHeroMotion& Motion) const;
	void SetSource(ESource NewSource, EMurimHeroClip NewLead, double HalfLifeSec);
	void PlanByStride(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, double Dt);
	void PlanByClip(const FMurimHeroClipSet& Clips, double Dt);
	void PlanLoopFoot(const FMurimHeroClipSet& Clips, const FMurimHeroMotion& Motion, int32 Side, double Dt);
	void SwingIntoLoop(const FMurimHeroClipSet& Clips, int32 Side, double LiftSec, double Dt);
	void PlanClipFoot(const FMurimHeroClipSet& Clips, int32 Side, double Dt);

	FMurimHeroScore Score;
	ESource Source = ESource::None;
	EMurimHeroClip Lead = EMurimHeroClip::Count;
	double SourceSec = 0.0;
	double IdleSec = 0.0;
	double NextShiftSec = 0.0;
	double LastStride01 = 0.0;
	double StepSec = 0.0;
	double StopEntrySpeed = 0.0;
	double LastFacingDeg = 0.0;
	double StillFacingDeg = 0.0;
	double LandSinkSec = 1.0;
	bool bSwapFeet = false;  // The clips run half a stride from Stride01, after a start or pivot led by the other foot
	double StrideTrim = 0.0; // What is left of a smaller difference. Fades within a few strides
	bool bHasLast = false;
	bool bByStride = false;
	FRandomStream Random{GSeed};

	static constexpr int32 GSeed = 30026; // Fixed, so every run shows the same idle
};
