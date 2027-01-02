#include "MurimResidentMoveModel.h"

using EMove = EMurimResidentMove;
using EPosture = EMurimResidentPosture;

namespace
{
bool IsDoor(EMove Move)
{
	return Move == EMove::DoorPush || Move == EMove::DoorPull || Move == EMove::DoorSlide;
}

/** Something is on its way between the ground and the body. Holding the bundle is the end of picking it up. */
bool IsTransfer(EMove Move, bool bHasBundle)
{
	return Move == EMove::TakeOff || Move == EMove::PutOn || Move == EMove::PutDown ||
	       (Move == EMove::PickUp && !bHasBundle);
}

/** Moves with load and tools in the stance's own hands, but no walk and nothing on the way through a door. */
bool NeedsThings(EMove Goal)
{
	return Goal == EMove::Work || Goal == EMove::Salute || Goal == EMove::GestureOut;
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
	default:
		return MurimResidentMoves::WithThings(Goal);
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
		return EMove::WalkBare;
	case EMove::Frail:
		return EMove::FrailBare;
	case EMove::Snow:
		return EMove::SnowBare;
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

bool FMurimResidentMoveModel::HoldsStill() const
{
	return State.Posture != EPosture::Standing || Now == EMove::SitDown || Now == EMove::LieDown ||
	       IsTransfer(Now, State.bBundle);
}

bool FMurimResidentMoveModel::IsGoingToSit() const
{
	return Now == EMove::SitDown || Now == EMove::LieDown || Queue.Contains(EMove::SitDown) ||
	       Queue.Contains(EMove::LieDown);
}

EMove FMurimResidentMoveModel::ClipFor(EMove Move) const
{
	if (!State.bThingsOff || NeedsThingsOff(Move))
	{
		return Move;
	}
	const EMove Other = Bare(Move);
	if (!Lengths.Has(Other) && MurimResidentMoves::IsGait(Move) && Lengths.Has(EMove::WalkBare))
	{
		return EMove::WalkBare; // Better the wrong walk than hands around a tool that is not there
	}
	return Lengths.Has(Other) ? Other : Move;
}

double FMurimResidentMoveModel::LengthOf(EMove Move) const
{
	return Lengths.Sec[static_cast<int32>(ClipFor(Move))];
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

void FMurimResidentMoveModel::Relearn(const FMurimResidentMoveLengths& InLengths)
{
	Lengths = InLengths;
	for (const EMove Move : Queue)
	{
		if (Move != EMove::Idle && !Lengths.Has(Move))
		{
			Queue.Reset(); // They stay in the posture that they are in
			break;
		}
	}
}

TArray<EMove> FMurimResidentMoveModel::WayTo(EMove Goal, EMurimResidentThings Things) const
{
	FWay Way;
	return FindWay(Settled(Goal), Things, Way) ? TArray<EMove>(Way.Moves) : TArray<EMove>();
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

/** Onto the feet, as far as the goal needs it. Load and tools can only be set down standing. */
void FMurimResidentMoveModel::PlanUp(FWay& Way, EPosture Wanted, bool bThingsOff) const
{
	const bool bUp = Wanted == EPosture::Standing || (bThingsOff && !Way.Then.bThingsOff);
	if (Way.Then.Posture == EPosture::Lying && (bUp || Wanted != EPosture::Lying))
	{
		Way.Add(EMove::GetUp);
	}
	if (Way.Then.Posture == EPosture::Seated && bUp)
	{
		Way.Add(EMove::StandUp);
	}
}

bool FMurimResidentMoveModel::KeepsBundle(EMove Goal) const
{
	return Goal == EMove::PutDown || Goal == EMove::PickUp || Goal == EMove::Idle || NeedsBundle(Goal);
}

/** Load and tools off or on again. False if the goal needs them and they are out of reach. */
bool FMurimResidentMoveModel::PlanThings(FWay& Way, EMove Goal, bool bThingsOff, EMurimResidentThings Things) const
{
	if (bThingsOff)
	{
		if (Way.Then.Posture == EPosture::Standing && !Way.Then.bThingsOff && Goal != EMove::TakeOff)
		{
			Way.Add(EMove::TakeOff);
		}
		return true;
	}
	if (!Way.Then.bThingsOff || !(NeedsThings(Goal) || MurimResidentMoves::IsGait(Goal)))
	{
		return true;
	}
	if (Things == EMurimResidentThings::TakeAlong)
	{
		Way.Add(EMove::PutOn);
		return true;
	}
	// Empty hands would write, ring or drill in the air
	return Things != EMurimResidentThings::OutOfReach || !NeedsThings(Goal);
}

bool FMurimResidentMoveModel::PlanHands(FWay& Way, EMove Goal, bool bThingsOff, EMurimResidentThings Things) const
{
	if (Way.Then.bBundle && !KeepsBundle(Goal))
	{
		Way.Add(EMove::PutDown);
	}
	if (!PlanThings(Way, Goal, bThingsOff, Things))
	{
		return false;
	}
	if (NeedsBundle(Goal) && !Way.Then.bBundle)
	{
		Way.Add(EMove::PickUp);
	}
	return true;
}

void FMurimResidentMoveModel::PlanDown(FWay& Way, EPosture Wanted) const
{
	const bool bBySitting = Wanted == EPosture::Seated || (Wanted == EPosture::Lying && !Lengths.bDoze);
	if (Way.Then.Posture == EPosture::Standing && bBySitting)
	{
		Way.Add(EMove::SitDown);
	}
	if (Wanted == EPosture::Lying && Way.Then.Posture != Wanted)
	{
		Way.Add(EMove::LieDown);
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

bool FMurimResidentMoveModel::HasWayBack(EMove Move) const
{
	switch (Move)
	{
	case EMove::SitDown:
		return Lengths.Has(EMove::StandUp);
	case EMove::LieDown:
		return Lengths.Has(EMove::GetUp);
	case EMove::TakeOff:
		return Lengths.Has(EMove::PutOn);
	case EMove::PickUp:
		return Lengths.Has(EMove::PutDown);
	default:
		return true;
	}
}

bool FMurimResidentMoveModel::FindWay(EMove Goal, EMurimResidentThings Things, FWay& Out) const
{
	Out = FWay{};
	Out.Then = State;
	if (!IsSteady(Now) && !CanCut(Now) && !IsHolding())
	{
		Out.Then.Finish(Now); // What is under way comes to its end first
	}
	const EPosture Wanted = PostureFor(Goal);
	const bool bThingsOff = NeedsThingsOff(Goal) || (Wanted == EPosture::Lying && Out.Then.Posture != Wanted);
	PlanUp(Out, Wanted, bThingsOff);
	if (!PlanHands(Out, Goal, bThingsOff, Things))
	{
		return false;
	}
	PlanDown(Out, Wanted);
	if (!Out.Then.Has(Goal))
	{
		Out.Moves.Add(Goal);
	}
	for (const EMove Move : Out.Moves)
	{
		if ((Move != EMove::Idle && !Lengths.Has(Move)) || !HasWayBack(Move))
		{
			return false;
		}
	}
	return true;
}

void FMurimResidentMoveModel::Advance()
{
	while (!Queue.IsEmpty())
	{
		const EMove Next = Queue[0];
		Queue.RemoveAt(0);
		if (Next != EMove::Idle || !IsHolding())
		{
			Begin(Next);
			return;
		}
	}
	if (!IsSteady(Now) && !IsHolding())
	{
		Begin(Steady());
	}
}

bool FMurimResidentMoveModel::CanAsk(EMove Goal, EMurimResidentThings Things) const
{
	FWay Way;
	const bool bArmsFull = State.bBundle && (Goal == EMove::Salute || Goal == EMove::GestureOut || IsDoor(Goal));
	return (Goal == EMove::Idle || Lengths.Has(Goal)) && !bArmsFull && FindWay(Settled(Goal), Things, Way);
}

bool FMurimResidentMoveModel::IsReadyFor(EMove Goal, EMurimResidentThings Things) const
{
	FWay Way;
	return CanLeave() && FindWay(Settled(Goal), Things, Way) && Way.Moves.Num() == 1;
}

bool FMurimResidentMoveModel::Ask(EMove Goal, EMurimResidentThings Things)
{
	if (!CanAsk(Goal, Things))
	{
		return false;
	}
	Goal = Settled(Goal);
	if (IsSteady(Goal) && (Queue.IsEmpty() ? Now == Goal : Queue.Last() == Goal))
	{
		return true;
	}
	FWay Way;
	FindWay(Goal, Things, Way);
	Queue = MoveTemp(Way.Moves);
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
	// The bundle has no place in the arms of a stumble, and a thing half set down would hang in the air.
	if (!bWay || !Lengths.Has(Way) || HoldsStill() || State.bBundle)
	{
		return false;
	}
	Queue.Reset();
	Begin(Way);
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
