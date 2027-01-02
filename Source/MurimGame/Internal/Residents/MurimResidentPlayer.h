#pragma once

#include "CoreMinimal.h"
#include "MurimResidentMoveTypes.h"
#include "Residents/MurimResidentRig.h"

class UAnimSequence;
enum class EMurimResidentFit : uint8;

/** One clip of one person with what its feet do, read from the sequence when the clip is first played. */
struct MURIMGAME_API FMurimResidentClip
{
	struct FKey
	{
		FMurimResidentSole Sole;
		FVector HipCm = FVector::ZeroVector;
	};

	const UAnimSequence* Sequence = nullptr; // The anim instance keeps it alive
	FMurimResidentClipSpec Spec;
	TArray<FKey> Keys[2];
	double LengthSec = 0.0;

	void Track(const FMurimResidentRig& Rig);
	FKey At(int32 Side, double Share01) const;
	/** How the foot stands to its plants at this share. Everything but the speed and the stride. */
	void Ask(int32 Side, double Share01, FMurimResidentFootAsk& Out) const;
};

/** What the actor knows and the clips do not. World space. */
struct MURIMGAME_API FMurimResidentPlace
{
	FVector FeetCm = FVector::ZeroVector;
	double YawDeg = 0.0;
	double YawLeftDeg = 0.0; // Of a turn whose end is known, otherwise 0
	double StopInCm = -1.0;
	double HeightScale = 1.0; // The look scales the mesh uniformly about the soles
	double StepSec = 0.30;
	double SeatLiftCm = 0.0; // Of the real seat over the one in the clips
};

/**
 * Plays the body and moves the feet of one resident (v0.4.0). Clips lie over each other and the upper one blends in.
 * The feet follow the uppermost clip through the step model. Game thread only. The proxy takes a copy of the outcome.
 */
class MURIMGAME_API FMurimResidentPlayer
{
public:
	struct FLayer
	{
		const UAnimSequence* Sequence = nullptr;
		double Sec = 0.0;
		double Weight = 1.0;
	};
	using FLayers = TArray<FLayer, TInlineAllocator<4>>;

	/** What the worker needs to pose the body. */
	struct FOutcome
	{
		FLayers Layers;
		FMurimResidentFootPose Feet[2];
		FVector ShiftCm = FVector::ZeroVector; // Of the whole body, world axes
		double PackPhase = -1.0;               // From the floor to the shoulders, reversed when unloading
		double HandOver = 0.0;                 // Match loose hand tools to their worn pose at the cut
		double LookAhead = 1.0;
		double WorkTurnDeg = 0.0; // Move the hands and their tools with the shoulders
		double AtStool = 0.0;     // Adjust the resting hand as the hips settle onto the seat
		double OnQuilt = 0.0;
		double GatherCuff = 0.0;
		FVector2D DrapeCm = FVector2D::ZeroVector;
		double PalmLiftCm = 0.0;
		double OnBolster = 0.0;
		double ThreadTiltDeg = 0.0;
		double ThreadDropCm = 0.0;
		double Tuck[2] = {};
		double LowerHeelCm[2] = {};
		EMurimResidentFit Fit{};
		bool bFeet = false;
	};

	void Configure(const FMurimResidentRig& InRig, const UAnimSequence* Stance, double StanceSec);
	void FitHandwork(EMurimResidentFit Fit)
	{
		Outcome.Fit = Fit;
	}
	bool WatchesHands() const;
	void SetClip(const FMurimResidentClipSpec& Spec, const UAnimSequence* Sequence);
	void ForgetClip(EMurimResidentMove Move)
	{
		Clips.Remove(Move);
	}
	bool Has(EMurimResidentMove Move) const
	{
		return Clips.Contains(Move);
	}
	const FMurimResidentClip* Find(EMurimResidentMove Move) const
	{
		return Clips.Find(Move);
	}
	double LengthOf(EMurimResidentMove Move) const;

	void Play(EMurimResidentMove Move, double Sec);
	static constexpr double MealGripSec = 0.52;
	static constexpr double BroomGripSec = 0.32;
	static constexpr double MostCyclesPerSec = 1.2;
	void SetHandoffTime(double SecondsFromEdge);
	void SetLaneSeed(TOptional<uint64> Seed)
	{
		LaneSeed = Seed;
	}
	void PlantAtDestination()
	{
		bSeat = true;
	}
	/** Back to the stance at once, feet and all. */
	void Reset();
	void SetSpeed(double CmPerSec, double StrideShare = 1.0)
	{
		SpeedCm = CmPerSec;
		WantedStride = FMath::IsFinite(StrideShare) ? FMath::Clamp(StrideShare, 0.5, 1.0) : 1.0;
	}
	double GetSpeed() const
	{
		return SpeedCm;
	}
	/** Leans the body off its place, for a stumble or to reach something. The feet step after it. */
	void SetSway(const FVector& GoalCm, double Sec)
	{
		SwayGoalCm = GoalCm;
		SwaySec = Sec;
	}
	const FVector& GetSway() const
	{
		return SwayCm;
	}
	void Update(double DeltaSec, const FMurimResidentPlace& Place, const IMurimResidentGround& Ground);

	EMurimResidentMove GetMove() const
	{
		return Layers.IsEmpty() ? EMurimResidentMove::Idle : Layers.Last().Move;
	}
	double GetSeconds() const
	{
		return Layers.IsEmpty() ? 0.0 : Layers.Last().Sec;
	}
	void SkipTo(double Sec)
	{
		if (!Layers.IsEmpty())
		{
			Layers.Last().Sec = Sec;
		}
	}
	/** True when a clip that plays once had not come to its end. It is there now, with nothing blended. */
	bool SkipToEnd();
	/** Whoever was out of view goes on where the rules are by now, not where they were last seen. */
	void KeepTime(double RuleSec, double DeltaSec);
	bool IsBlending() const
	{
		return Layers.Num() > 1 && Layers.Last().Blend01 < 1.0;
	}
	double GetGaitShare() const
	{
		return Phase01;
	}
	/** In the stance, both soles down and nothing on its way. */
	bool IsStanding() const;
	const FOutcome& GetOutcome() const
	{
		return Outcome;
	}
	const FMurimResidentStepModel& GetSteps() const
	{
		return Steps;
	}

private:
	struct FPlay
	{
		EMurimResidentMove Move = EMurimResidentMove::Idle;
		double Sec = 0.0;
		double Blend01 = 1.0;
		double BlendSec = 0.2;
		TOptional<uint64> Rhythm;
		uint64 Cycle = 0;
		double Sample01 = -1.0;
		double TurnDeg = 0.0;
		double GripSec = 0.0;
		double EdgeSec = 0.0;
		double LevelStride = 1.0;
		bool bFresh = true; // Its first frame shows the moment it was asked for

		void AdvanceCycle(double Length);
	};

	const FMurimResidentClip* Tracked(EMurimResidentMove Move);
	void PrepareLaneLayer(FPlay& Layer, EMurimResidentMove Before) const;
	double ShareOf(const FPlay& Layer, const FMurimResidentClip& Clip) const;
	double PhaseToStart(const FMurimResidentClip& Gait) const;
	void AdvanceGait(double DeltaSec);
	void AdvanceLayers(double DeltaSec);
	void SampleLayers();
	void SampleHandover(EMurimResidentMove Move, const FMurimResidentClip& Clip, double Share);
	void AdvanceSway(double DeltaSec);
	/** Where the lean will be, as long as nothing else is asked. */
	FVector SwayAfter(double Sec) const;
	void ReadBody(double DeltaSec, const FMurimResidentPlace& Place, FMurimResidentStepInput& Out);
	void AskFeet(const FMurimResidentPlace& Place, FMurimResidentStepInput& Out);
	double SeatShare(double HipHeightCm);
	bool WasMoved(double DeltaSec, const FMurimResidentPlace& Place) const;

	FMurimResidentRig Rig;
	TMap<EMurimResidentMove, FMurimResidentClip> Clips;
	TArray<FPlay, TInlineAllocator<5>> Layers;
	FMurimResidentStepModel Steps;
	FOutcome Outcome;
	TOptional<uint64> LaneSeed;
	FVector SwayCm = FVector::ZeroVector;
	FVector SwayGoalCm = FVector::ZeroVector;
	FVector SwaySpeed = FVector::ZeroVector;
	FVector WasFeetCm = FVector::ZeroVector;
	double WasYawDeg = 0.0;
	double YawRate = 0.0;
	double SwaySec = 0.2;
	double HeightScale = 1.0;
	double SpeedCm = 0.0;
	double WantedStride = 1.0;
	double Stride = 1.0;
	double Phase01 = 0.0;
	double HipLiftCm = 0.0;
	bool bSeat = true; // The feet have to be put down anew
};
