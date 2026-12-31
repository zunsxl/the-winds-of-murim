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

/** What becomes of load and tools that somebody has set down when the next move would need them. */
enum class EMurimResidentThings : uint8
{
	TakeAlong, // They stand within reach and are taken up first
	Leave,     // They are meant to stay behind
	OutOfReach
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
	/** Some clips are gone. Whoever sits, lies or is in a move goes on from there. */
	void Relearn(const FMurimResidentMoveLengths& InLengths);
	/** Everything that would be played from here to the goal, or nothing when it cannot be done. */
	TArray<EMurimResidentMove> WayTo(EMurimResidentMove Goal, EMurimResidentThings Things) const;
	/** The clip for the same move with free hands. */
	static EMurimResidentMove Bare(EMurimResidentMove Move);
	void Reset();

	/**
	 * Replaces whatever was still to come. False, and then nothing changes, when the person has no such clip, lacks one
	 * on the way there, or would need things that stand out of reach. Without them people only walk.
	 */
	bool Ask(EMurimResidentMove Goal, EMurimResidentThings Things = EMurimResidentThings::TakeAlong);
	/** Whether Ask would accept it. */
	bool CanAsk(EMurimResidentMove Goal, EMurimResidentThings Things = EMurimResidentThings::TakeAlong) const;
	/** Nothing has to be done before this goal can begin. */
	bool IsReadyFor(EMurimResidentMove Goal, EMurimResidentThings Things = EMurimResidentThings::TakeAlong) const;
	/** At once. Only somebody who stands, with free arms and nothing half set down, can stumble. */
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
	EMurimResidentMove GetClip() const
	{
		return ClipFor(Now);
	}
	/** The clip that a move is played with while load and tools are where they are now. */
	EMurimResidentMove ClipFor(EMurimResidentMove Move) const;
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
	/** Between two postures, or setting down or taking up something. The feet belong to the clip until it is over. */
	bool HoldsStill() const;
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
	using FMoves = TArray<EMurimResidentMove, TInlineAllocator<8>>;
	struct FWay
	{
		FState Then;
		FMoves Moves;

		void Add(EMurimResidentMove Move)
		{
			Moves.Add(Move);
			Then.Finish(Move);
		}
	};
	/** Everything from here to the goal. False when it cannot be done, see Ask. */
	bool FindWay(EMurimResidentMove Goal, EMurimResidentThings Things, FWay& Out) const;
	bool PlanThings(FWay& Way, EMurimResidentMove Goal, bool bThingsOff, EMurimResidentThings Things) const;
	bool PlanHands(FWay& Way, EMurimResidentMove Goal, bool bThingsOff, EMurimResidentThings Things) const;
	void PlanUp(FWay& Way, EMurimResidentPosture Wanted, bool bThingsOff) const;
	void PlanDown(FWay& Way, EMurimResidentPosture Wanted) const;
	/** Nobody sits down who could not get up again. */
	bool HasWayBack(EMurimResidentMove Move) const;
	void Begin(EMurimResidentMove Move);
	void Advance();
	EMurimResidentMove Steady() const;

	FMurimResidentMoveLengths Lengths;
	FMoves Queue;
	EMurimResidentMove Now = EMurimResidentMove::Idle;
	FState State;
	double Seconds = 0.0;
	int32 Serial = 0;
};
