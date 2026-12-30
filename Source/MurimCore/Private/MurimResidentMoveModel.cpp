#include "MurimResidentMoveModel.h"

using EMove = EMurimResidentMove;
using EPosture = EMurimResidentPosture;

namespace
{
bool IsDoor(EMove Move)
{
	return Move == EMove::DoorPush || Move == EMove::DoorPull || Move == EMove::DoorSlide;
}

/** Somebody who is asked to sit down or get up wants to end up there. */
EMove Settled(EMove Goal)
{
	switch (Goal)
	{
	case EMove::SitDown:
	case EMove::SitDownBare:
	case EMove::SitBare:
		return EMove::Sit;
	case EMove::LieDown:
		return EMove::Sleep;
	case EMove::StandUp:
	case EMove::StandUpBare:
	case EMove::GetUp:
	case EMove::Rest:
		return EMove::Idle;
	case EMove::WalkBare:
		return EMove::Walk;
	default:
		return Goal;
	}
}
} // namespace

bool FMurimResidentMoveModel::CanCut(EMove Move)
{
	return Move == EMove::Salute || IsDoor(Move) ||
	       (IsSteady(Move) && Move != EMove::Sleep && Move != EMove::Sit && Move != EMove::Eat);
}

/** The posture in which a move is played. The ways in and out begin in one and end in another. */
EPosture FMurimResidentMoveModel::PostureFor(EMove Move)
{
	switch (Move)
	{
	case EMove::Sit:
	case EMove::Eat:
	case EMove::StandUp:
		return EPosture::Seated;
	case EMove::Sleep:
	case EMove::GetUp:
		return EPosture::Lying;
	default:
		return EPosture::Standing;
	}
}

EMove FMurimResidentMoveModel::Bare(EMove Move)
{
	switch (Move)
	{
	case EMove::Idle:
		return EMove::Rest;
	case EMove::Walk:
	case EMove::Loaded:
	case EMove::Frail:
	case EMove::Snow:
		return EMove::WalkBare;
	case EMove::SitDown:
		return EMove::SitDownBare;
	case EMove::Sit:
		return EMove::SitBare;
	case EMove::StandUp:
		return EMove::StandUpBare;
	default:
		return Move;
	}
}

bool FMurimResidentMoveModel::IsGoingToSit() const
{
	return Now == EMove::SitDown || Now == EMove::LieDown || Queue.Contains(EMove::SitDown) ||
	       Queue.Contains(EMove::LieDown);
}

EMove FMurimResidentMoveModel::GetClip() const
{
	const EMove Other = Bare(Now);
	return State.bThingsOff && !NeedsThingsOff(Now) && Lengths.Has(Other) ? Other : Now;
}

double FMurimResidentMoveModel::LengthOf(EMove Move) const
{
	const EMove Other = Bare(Move);
	const bool bBare = State.bThingsOff && !NeedsThingsOff(Move) && Lengths.Has(Other);
	return Lengths.Sec[static_cast<int32>(bBare ? Other : Move)];
}

void FMurimResidentMoveModel::FState::Finish(EMove Move)
{
	switch (Move)
	{
	case EMove::SitDown:
		Posture = EPosture::Seated;
		break;
	case EMove::LieDown:
		Posture = EPosture::Lying;
		break;
	case EMove::StandUp:
		Posture = EPosture::Standing;
		break;
	case EMove::GetUp:
		Posture = bDoze ? EPosture::Standing : EPosture::Seated; // Out of bed they sit on its edge first
		break;
	case EMove::PickUp:
	case EMove::PutDown:
		bBundle = Move == EMove::PickUp;
		break;
	case EMove::TakeOff:
	case EMove::PutOn:
		bThingsOff = Move == EMove::TakeOff;
		break;
	default:
		break;
	}
}

void FMurimResidentMoveModel::Configure(const FMurimResidentMoveLengths& InLengths)
{
	Lengths = InLengths;
	Reset();
}

void FMurimResidentMoveModel::Reset()
{
	Queue.Reset();
	State = FState{};
	State.bDoze = Lengths.bDoze;
	Begin(EMove::Idle);
}

EMove FMurimResidentMoveModel::Steady() const
{
	if (State.Posture == EPosture::Seated)
	{
		return Lengths.Has(EMove::Sit) ? EMove::Sit : EMove::Idle;
	}
	return State.Posture == EPosture::Lying && Lengths.Has(EMove::Sleep) ? EMove::Sleep : EMove::Idle;
}

void FMurimResidentMoveModel::Begin(EMove Move)
{
	const bool bHolds = Move == EMove::Idle && State.bBundle && Lengths.Has(EMove::PickUp);
	Now = bHolds ? EMove::PickUp : Move;
	Seconds = bHolds ? Lengths.Sec[static_cast<int32>(EMove::PickUp)] : 0.0;
	++Serial;
}

void FMurimResidentMoveModel::Add(FState& Then, EMove Move)
{
	Queue.Add(Move);
	Then.Finish(Move);
}

/** Onto the feet, as far as the goal needs it. Load and tools can only be set down standing. */
void FMurimResidentMoveModel::PlanUp(FState& Then, EPosture Wanted, bool bThingsOff)
{
	const bool bUp = Wanted == EPosture::Standing || (bThingsOff && !Then.bThingsOff);
	if (Then.Posture == EPosture::Lying && (bUp || Wanted != EPosture::Lying))
	{
		Add(Then, EMove::GetUp);
	}
	if (Then.Posture == EPosture::Seated && bUp)
	{
		Add(Then, EMove::StandUp);
	}
}

bool FMurimResidentMoveModel::KeepsBundle(EMove Goal) const
{
	return Goal == EMove::PutDown || Goal == EMove::PickUp || Goal == EMove::Idle || NeedsBundle(Goal);
}

void FMurimResidentMoveModel::PlanHands(FState& Then, EMove Goal, bool bThingsOff, bool bLeaveThings)
{
	if (Then.bBundle && !KeepsBundle(Goal))
	{
		Add(Then, EMove::PutDown);
	}
	if (Then.Posture == EPosture::Standing && bThingsOff && !Then.bThingsOff && Goal != EMove::TakeOff)
	{
		Add(Then, EMove::TakeOff);
	}
	else if (Then.bThingsOff && !bThingsOff && !bLeaveThings && MurimResidentMoves::IsGait(Goal))
	{
		Add(Then, EMove::PutOn);
	}
	if (NeedsBundle(Goal) && !Then.bBundle)
	{
		Add(Then, EMove::PickUp);
	}
}

void FMurimResidentMoveModel::PlanDown(FState& Then, EPosture Wanted)
{
	const bool bBySitting = Wanted == EPosture::Seated || (Wanted == EPosture::Lying && !Lengths.bDoze);
	if (Then.Posture == EPosture::Standing && bBySitting)
	{
		Add(Then, EMove::SitDown);
	}
	if (Wanted == EPosture::Lying && Then.Posture != Wanted)
	{
		Add(Then, EMove::LieDown);
	}
}

/** Whether hands and back are already as this goal would leave them. */
bool FMurimResidentMoveModel::FState::Has(EMove Goal) const
{
	switch (Goal)
	{
	case EMove::PickUp:
		return bBundle;
	case EMove::PutDown:
		return !bBundle;
	case EMove::TakeOff:
		return bThingsOff;
	case EMove::PutOn:
		return !bThingsOff;
	default:
		return false;
	}
}

void FMurimResidentMoveModel::Plan(EMove Goal, bool bLeaveThings)
{
	Queue.Reset();
	FState Then = State;
	if (!IsSteady(Now) && !CanCut(Now) && !IsHolding())
	{
		Then.Finish(Now); // What is under way comes to its end first
	}
	const EPosture Wanted = PostureFor(Goal);
	const bool bThingsOff = NeedsThingsOff(Goal) || (Wanted == EPosture::Lying && Then.Posture != Wanted);
	PlanUp(Then, Wanted, bThingsOff);
	PlanHands(Then, Goal, bThingsOff, bLeaveThings);
	PlanDown(Then, Wanted);
	if (!Then.Has(Goal))
	{
		Queue.Add(Goal);
	}
}

/** A move without a clip counts as done, so that a missing way in never keeps somebody from their bed. */
void FMurimResidentMoveModel::Advance()
{
	while (!Queue.IsEmpty())
	{
		const EMove Next = Queue[0];
		Queue.RemoveAt(0);
		if (Next == EMove::Idle ? !IsHolding() : Lengths.Has(Next))
		{
			Begin(Next);
			return;
		}
		State.Finish(Next);
	}
	if (!IsSteady(Now) && !IsHolding())
	{
		Begin(Steady());
	}
}

bool FMurimResidentMoveModel::Ask(EMove Goal, bool bLeaveThings)
{
	if (Goal != EMove::Idle && !Lengths.Has(Goal))
	{
		return false;
	}
	if (State.bBundle && (Goal == EMove::Salute || Goal == EMove::GestureOut || IsDoor(Goal)))
	{
		return false; // Both arms are full
	}
	Goal = Settled(Goal);
	if (IsSteady(Goal) && (Queue.IsEmpty() ? Now == Goal : Queue.Last() == Goal))
	{
		return true;
	}
	Plan(Goal, bLeaveThings);
	if (IsSteady(Now) || IsHolding() || (CanCut(Now) && MurimResidentMoves::IsGait(Goal)))
	{
		Advance();
	}
	return true;
}

bool FMurimResidentMoveModel::Stumble(EMove Way)
{
	const bool bWay =
	    Way == EMove::StumbleF || Way == EMove::StumbleB || Way == EMove::StumbleL || Way == EMove::StumbleR;
	const bool bOnTheWay =
	    Now == EMove::SitDown || Now == EMove::LieDown || Now == EMove::StandUp || Now == EMove::GetUp;
	if (!bWay || State.Posture != EPosture::Standing || bOnTheWay)
	{
		return false;
	}
	Queue.Reset();
	if (Lengths.Has(Way))
	{
		Begin(Way);
	}
	return true;
}

void FMurimResidentMoveModel::Rest()
{
	Queue.Reset();
	if (IsSteady(Now) && Now != Steady())
	{
		Begin(Steady());
	}
}

void FMurimResidentMoveModel::Step(double DeltaSec)
{
	if (!(DeltaSec > 0.0))
	{
		return;
	}
	Seconds += DeltaSec;
	if (IsSteady(Now))
	{
		if (!Queue.IsEmpty())
		{
			Advance();
		}
		return;
	}
	const double Length = LengthOf(Now);
	if (!IsHolding() && Seconds >= Length)
	{
		State.Finish(Now);
		Advance();
	}
}
