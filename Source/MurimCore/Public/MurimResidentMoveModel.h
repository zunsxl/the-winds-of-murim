#pragma once

#include "MurimResidentMoveTypes.h"

enum class EMurimResidentPosture : uint8
{
	Standing,
	Seated,
	Lying
};

/** What the rules have to know about one person's clips. A length of 0 means that there is none. */
struct MURIMCORE_API FMurimResidentMoveLengths
{
	double Sec[static_cast<int32>(EMurimResidentMove::Count)] = {};
	bool bAside[static_cast<int32>(EMurimResidentMove::Count)] = {};
	bool bDoze = false;              // Sleeps seated, straight from standing and back
	bool bLoadedNeedsBundle = false; // Somebody with no load of their own carries the shared one in both arms

	bool Has(EMurimResidentMove Move) const
	{
		return Move < EMurimResidentMove::Count && Sec[static_cast<int32>(Move)] > 0.0;
	}
};

/**
 * Which move may follow which (v0.4.0). A request that does not suit the present posture goes through the way out
 * first: somebody asleep gets up, somebody with a bundle sets it down, and load and tools are taken up again before
 * leaving.
 */
class MURIMCORE_API FMurimResidentMoveModel
{
public:
	void Configure(const FMurimResidentMoveLengths& InLengths);
	void Reset();

	/** Replaces whatever was still to come. False when the person has no such clip, and then nothing changes. */
	bool Ask(EMurimResidentMove Goal, bool bLeaveThings = false);
	/** At once, whatever hands and body were doing. Only somebody who stands can stumble. */
	bool Stumble(EMurimResidentMove Way);
	/** Ends a loop such as work or a meal. The posture stays. */
	void Rest();
	void Step(double DeltaSec);
	/** Into the present clip, for a hand that has to arrive at a set moment. */
	void SkipTo(double InSeconds)
	{
		Seconds = FMath::Clamp(InSeconds, 0.0, LengthOf(Now));
	}

	EMurimResidentMove GetMove() const
	{
		return Now;
	}
	/** The clip for it, which is another one while load and tools stand aside. */
	EMurimResidentMove GetClip() const;
	double GetSeconds() const
	{
		return Seconds;
	}
	/** Counts up with every new clip, so that the same move twice in a row is noticed. */
	int32 GetSerial() const
	{
		return Serial;
	}
	EMurimResidentPosture GetPosture() const
	{
		return State.Posture;
	}
	bool HoldsBundle() const
	{
		return State.bBundle;
	}
	bool HasThingsOff() const
	{
		return State.bThingsOff;
	}
	/** The feet may carry the body off. */
	bool CanLeave() const
	{
		return State.Posture == EMurimResidentPosture::Standing && Queue.IsEmpty() && (IsHolding() || CanCut(Now));
	}
	/** Sits or lies down now or next, perhaps after setting something aside. */
	bool IsGoingToSit() const;
	/** Stands with the bundle in the arms, in the last frame of picking it up. */
	bool IsHolding() const
	{
		return State.bBundle && Now == EMurimResidentMove::PickUp;
	}
	/** Still on the way to what was asked for. */
	bool IsBusy() const
	{
		return !Queue.IsEmpty() || !(IsSteady(Now) || IsHolding());
	}

private:
	static bool IsSteady(EMurimResidentMove Move)
	{
		return MurimResidentMoves::IsLoop(Move);
	}
	/** A salute or a hand on a door gives way to walking. */
	static bool CanCut(EMurimResidentMove Move);
	static EMurimResidentPosture PostureFor(EMurimResidentMove Move);

	struct FState
	{
		EMurimResidentPosture Posture = EMurimResidentPosture::Standing;
		bool bBundle = false;
		bool bThingsOff = false;
		bool bDoze = false;

		void Finish(EMurimResidentMove Move);
		bool Has(EMurimResidentMove Goal) const;
	};

	static EMurimResidentMove Bare(EMurimResidentMove Move);
	double LengthOf(EMurimResidentMove Move) const;
	bool NeedsThingsOff(EMurimResidentMove Move) const
	{
		return Lengths.bAside[static_cast<int32>(Move)];
	}
	bool NeedsBundle(EMurimResidentMove Move) const
	{
		return Move == EMurimResidentMove::Loaded && Lengths.bLoadedNeedsBundle;
	}
	bool KeepsBundle(EMurimResidentMove Goal) const;
	void Plan(EMurimResidentMove Goal, bool bLeaveThings);
	void PlanUp(FState& Then, EMurimResidentPosture Wanted, bool bThingsOff);
	void PlanHands(FState& Then, EMurimResidentMove Goal, bool bThingsOff, bool bLeaveThings);
	void PlanDown(FState& Then, EMurimResidentPosture Wanted);
	void Add(FState& Then, EMurimResidentMove Move);
	void Begin(EMurimResidentMove Move);
	void Advance();
	EMurimResidentMove Steady() const;

	FMurimResidentMoveLengths Lengths;
	TArray<EMurimResidentMove> Queue;
	EMurimResidentMove Now = EMurimResidentMove::Idle;
	FState State;
	double Seconds = 0.0;
	int32 Serial = 0;
};
