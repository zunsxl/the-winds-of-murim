#include "Residents/MurimResidentMoveSubsystem.h"
#include "../Core/MurimStartupWorldGuard.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLaneSubsystem.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentSubsystem.h"
#include "World/MurimDoorActor.h"

namespace MurimResidentErrands
{
constexpr double LastWayCm = 200.0;
constexpr double LeastAsideCm = 35.0;
constexpr double StumbleCm = 45.0;
constexpr double StumbleOutSec = 0.20;
constexpr double StumbleHoldSec = 0.50;
constexpr double StumbleBackSec = 0.55;
// A stool of 34 by 34 and a bed of 95 by 200 cm. One centimetre more all round, or a skirt looks jagged at the rim.
const FVector2D StoolHalfCm(18.0, 18.0);
const FVector2D BedHalfCm(48.5, 101.0);
constexpr double BackOffCm = 30.0;
constexpr double HandHeightCm = 105.0;
constexpr double PalmAheadCm = 1.0; // The upright palm lies about this far ahead of the wrist
constexpr double WristBelowCm = 6.0;
constexpr double SpareCm = 1.5;
constexpr double MostReachCm = 48.0;   // With an elbow that still bends
constexpr double MostStepInCm = 110.0; // Two steps. No landing of the city is further off, see T-ENG-82
constexpr double MostStepBackCm = 45.0;
constexpr double LeanForStepCm = 14.0; // A step that is cut short by this much still brings the hand there, see LeanIn
constexpr double StepInCmPerSec = 127.0;
constexpr double SidewaysCmPerSec = 95.0; // One foot after the other
// A tray or an open ledger goes that much further than the hand.
constexpr double ClearlyWideCm = 15.0;
// Smaller things need less of a turn. The first of these with which the thing stays off the leaf is taken.
constexpr double ThingTurnsDeg[] = {0.0, 15.0, 30.0, 45.0, 60.0};
constexpr double ThingGapCm = 1.5;
constexpr double SpareReachCm = 3.0;
constexpr double ShoulderCm = 18.0; // From the middle of the body
constexpr double ShoulderOverHandCm = 33.0;
constexpr double MostAsideCm = 26.0; // From the middle of the body to the hand on its own side
constexpr double MostAsideWithBundleCm =
    12.0;                              // Side on, that shoulder is in the middle and the arm goes straight ahead
constexpr double BundleTurnDeg = 85.0; // With less, somebody's bundle comes to the leaf before the hand
constexpr double BundleGapCm = 2.0;    // Between the leaf and the nearest corner of the bundle
constexpr double HandSec = 0.40;
constexpr double OnLeafShare = 0.34; // Of every door clip, when the palm is up against the leaf
constexpr double QuickStepSec = 0.20;
constexpr double TrayStepSec = 0.30;

FVector WayOf(const AMurimResidentActor& Person, EMurimResidentSide Side)
{
	switch (Side)
	{
	case EMurimResidentSide::Front:
		return Person.GetActorForwardVector();
	case EMurimResidentSide::Back:
		return -Person.GetActorForwardVector();
	case EMurimResidentSide::Left:
		return -Person.GetActorRightVector();
	default:
		return Person.GetActorRightVector();
	}
}

EMurimResidentMove StumbleOf(EMurimResidentSide Side)
{
	switch (Side)
	{
	case EMurimResidentSide::Front:
		return EMurimResidentMove::StumbleF;
	case EMurimResidentSide::Back:
		return EMurimResidentMove::StumbleB;
	case EMurimResidentSide::Left:
		return EMurimResidentMove::StumbleL;
	default:
		return EMurimResidentMove::StumbleR;
	}
}
} // namespace MurimResidentErrands

bool UMurimResidentMoveSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

TStatId UMurimResidentMoveSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimResidentMoveSubsystem, STATGROUP_Tickables);
}

void UMurimResidentMoveSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	PreTick = FWorldDelegates::OnWorldPreActorTick.AddUObject(this, &UMurimResidentMoveSubsystem::OnPreActorTick);
}

void UMurimResidentMoveSubsystem::Deinitialize()
{
	FWorldDelegates::OnWorldPreActorTick.Remove(PreTick);
	Errands.Reset();
	Super::Deinitialize();
}

/** Bodies move before the actors tick. A pose made for where somebody stood a frame ago would drag their feet along. */
void UMurimResidentMoveSubsystem::OnPreActorTick(UWorld* InWorld, ELevelTick Type, float DeltaSeconds)
{
	if (InWorld != GetWorld() || Type == LEVELTICK_TimeOnly)
	{
		return;
	}
	bSteppedAhead = true;
	if (auto* Lane = InWorld->GetSubsystem<UMurimResidentLaneSubsystem>())
	{
		Lane->Step(DeltaSeconds);
	}
	Step(DeltaSeconds);
	if (auto* Navigation = InWorld->GetSubsystem<UMurimResidentNavigationSubsystem>())
	{
		Navigation->PassAhead(DeltaSeconds);
	}
}

void UMurimResidentMoveSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!bSteppedAhead)
	{
		Step(DeltaTime);
	}
	bSteppedAhead = false;
}

void UMurimResidentMoveSubsystem::Step(double DeltaSeconds)
{
	const auto* Cast = GetWorld() ? GetWorld()->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!Cast || !FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.0)
	{
		return;
	}
	const double Seconds = FMath::Min(DeltaSeconds, 0.25);
	for (AMurimResidentActor* Person : Cast->GetResidents())
	{
		if (!IsValid(Person) || Person->IsHeld())
		{
			continue;
		}
		StepOne(*Person, Seconds);
	}
	for (auto It = Errands.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
}

void UMurimResidentMoveSubsystem::StepOne(AMurimResidentActor& Person, double Seconds)
{
	Person.StepMoves(Seconds);
	if (FErrand* Errand = Errands.Find(&Person))
	{
		StepPerson(Person, *Errand, Seconds);
	}
}

void UMurimResidentMoveSubsystem::Forget(AMurimResidentActor& Person)
{
	Errands.Remove(&Person);
	Person.ResetMoves();
}

// --- Requests ------------------------------------------------------------------------------------------------------

bool UMurimResidentMoveSubsystem::CanAct(const AMurimResidentActor* Person) const
{
	return IsValid(Person) && Person->GetWorld() == GetWorld() && Person->GetAnim() && !Person->IsHeld();
}

bool UMurimResidentMoveSubsystem::IsWalking(AMurimResidentActor* Person) const
{
	const auto* Navigation = GetWorld()->GetSubsystem<UMurimResidentNavigationSubsystem>();
	const EMurimWalkState State = Navigation ? Navigation->GetState(Person) : EMurimWalkState::Idle;
	return State == EMurimWalkState::Walking || State == EMurimWalkState::Waiting;
}

bool UMurimResidentMoveSubsystem::IsOnTheMove(const AMurimResidentActor* Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(Person));
	return Errand && (Errand->FaceYawDeg.IsSet() || Errand->GoCm.IsSet() || Errand->SwaySec > 0.0 ||
	                  Errand->Then.IsSet() || Errand->BackCm.IsSet() || Errand->bFetchesThings || Errand->bOnSeat);
}

bool UMurimResidentMoveSubsystem::SetGait(AMurimResidentActor* Person, EMurimResidentMove Gait) const
{
	if (!CanAct(Person) || !MurimResidentMoves::IsGait(Gait))
	{
		return false;
	}
	Person->SetGait(Gait);
	return true;
}

bool UMurimResidentMoveSubsystem::DoStanding(AMurimResidentActor* Person, EMurimResidentMove Move)
{
	return CanAct(Person) && !IsWalking(Person) && !IsOnTheMove(Person) &&
	       Person->GetMoves().GetPosture() == EMurimResidentPosture::Standing && Person->Do(Move);
}

bool UMurimResidentMoveSubsystem::IsBooked(const FErrand& Errand)
{
	return Errand.bOnSeat || Errand.bFetchesThings || Errand.Then.IsSet() || Errand.BackCm.IsSet() ||
	       Errand.Seat.IsSet();
}

bool UMurimResidentMoveSubsystem::FaceYaw(AMurimResidentActor* Person, double WorldYawDeg)
{
	const FErrand* Known = CanAct(Person) ? Errands.Find(Person) : nullptr;
	if (!CanAct(Person) || IsWalking(Person) || !FMath::IsFinite(WorldYawDeg) || (Known && IsBooked(*Known)) ||
	    Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing)
	{
		return false;
	}
	Errands.FindOrAdd(Person).FaceYawDeg = FRotator::NormalizeAxis(WorldYawDeg);
	return true;
}

double UMurimResidentMoveSubsystem::RoomTowards(const AMurimResidentActor& Person, const FVector& Way, double Cm,
                                                FVector& OutFeet)
{
	constexpr double Part = 5.0;
	const FMurimFooting Footing(*Person.GetWorld(), &Person);
	OutFeet = Person.GetActorLocation();
	double Gone = 0.0;
	while (Gone + 0.01 < Cm)
	{
		const double By = FMath::Min(Part, Cm - Gone);
		FVector Next = OutFeet + Way * By;
		if (!Footing.FloorAt(Next, Next.Z) || !Footing.Clear(OutFeet, Next))
		{
			break;
		}
		OutFeet = Next;
		Gone += By;
	}
	return Gone;
}

bool UMurimResidentMoveSubsystem::StepAside(AMurimResidentActor* Person, EMurimResidentSide Side, double Cm)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || IsWalking(Person) || IsOnTheMove(Person) || !Person->GetMoves().CanLeave() ||
	    !FMath::IsFinite(Cm) || Cm < LeastAsideCm)
	{
		return false;
	}
	const bool bLoaded = Person->HasOwnLoad() || Person->GetMoves().HoldsBundle();
	if (bLoaded || Person->GetGait() == EMurimResidentMove::Frail ||
	    MurimResidentMoves::KindOf(Person->GetResident().Id) == EMurimResidentKind::Official)
	{
		return false; // She has to go round them
	}
	FVector Feet;
	if (RoomTowards(*Person, WayOf(*Person, Side), FMath::Min(Cm, 120.0), Feet) < LeastAsideCm)
	{
		return false;
	}
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.GoCm = Feet;
	Errand.PaceCmPerSec = 85.0;
	return true;
}

bool UMurimResidentMoveSubsystem::Stumble(AMurimResidentActor* Person, EMurimResidentSide Side)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || !Person->Stumble(StumbleOf(Side)))
	{
		return false;
	}
	FVector Feet;
	const FVector Way = WayOf(*Person, Side);
	const double Cm = RoomTowards(*Person, Way, StumbleCm, Feet);
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.Door.Reset(); // A hand that was out comes back by itself
	Errand.SpeedCmPerSec = 0.0;
	if (!IsBooked(Errand))
	{
		Errand.GoCm.Reset(); // A step aside on top of this would go beyond the room just measured
	}
	Errand.SwayCm = Way * Cm;
	Errand.SwaySec = StumbleHoldSec + StumbleBackSec;
	Person->GetAnim()->SetSway(Errand.SwayCm, StumbleOutSec);
	Person->GetAnim()->SetStepSeconds(QuickStepSec);
	return true;
}

void UMurimResidentMoveSubsystem::FSeat::IgnoreSupport(FMurimFooting& Footing) const
{
	Footing.IgnoreFurniture(MiddleCm + FVector(0.0, 0.0, HullCm - TopCm), HalfCm, YawDeg, HullCm);
}

bool UMurimResidentMoveSubsystem::SettleAt(AMurimResidentActor& Person, const FSettle& Settle)
{
	using namespace MurimResidentErrands;
	Person.PrepareThings(); // On the seat it would be too late to find out that something is missing
	const FRotator Facing(0.0, Settle.Place.Rotator().Yaw, 0.0);
	const FVector Middle = Settle.Place.GetLocation();
	FVector Feet = Middle - Facing.RotateVector(Settle.MiddleInBody);
	const FVector Here = Person.GetActorLocation();
	if (Middle.ContainsNaN() || IsWalking(&Person) || IsOnTheMove(&Person) || !Person.CanAsk(Settle.Then) ||
	    Person.GetMoves().GetPosture() != EMurimResidentPosture::Standing || FVector::Dist2D(Feet, Here) > LastWayCm ||
	    FMath::Abs(Middle.Z - Here.Z) > 2.0 * FMurimFooting::StepCm)
	{
		return false;
	}
	const FVector Top = Middle + FVector(0.0, 0.0, Settle.TopCm);
	FMurimFooting Footing(*Person.GetWorld(), &Person);
	const FSeat Seat{Top,          Settle.HalfCm, Facing.Yaw,
	                 Settle.TopCm, Here,          Settle.HullCm > 0.0 ? Settle.HullCm : Settle.TopCm};
	Seat.IgnoreSupport(Footing);
	Feet.Z = Middle.Z;
	if (!Footing.FloorAt(Feet, Feet.Z) || !Footing.CanStand(Feet))
	{
		return false;
	}
	FErrand& Errand = Errands.FindOrAdd(&Person);
	Errand.Door.Reset(); // An arm that is still out comes back on the way
	GiveUp(Errand);
	Errand.SpeedCmPerSec = 0.0;
	Errand.SettleSec = 0.0;
	Errand.bTriedToFetch = false;
	Errand.bOtherExit = false;
	Errand.GoCm = Feet;
	Errand.FaceYawDeg = Facing.Yaw;
	Errand.PaceCmPerSec = 70.0;
	Errand.Then = Settle.Then;
	Errand.Seat = Seat;
	return true;
}

namespace MurimResidentErrands
{
/** 1 at the height that the clips and their facts were made for. */
double HeightOf(const AMurimResidentActor& Person)
{
	return Person.GetMesh()->GetRelativeScale3D().Z;
}
} // namespace MurimResidentErrands

bool UMurimResidentMoveSubsystem::SitAt(AMurimResidentActor* Person, const FTransform& Seat, double TopCm)
{
	if (!CanAct(Person) || !Person->CanDo(EMurimResidentMove::Sit) || !(TopCm >= 37.0 && TopCm <= 50.0))
	{
		return false;
	}
	const FMurimResidentMoves& Facts = Person->GetMoveFacts();
	const FVector Middle(Facts.FeetCm[0] - Facts.SeatBackCm, Facts.FeetCm[1], 0.0);
	return SettleAt(*Person, {Seat, Middle * MurimResidentErrands::HeightOf(*Person), MurimResidentErrands::StoolHalfCm,
	                          TopCm, EMurimResidentMove::Sit});
}

bool UMurimResidentMoveSubsystem::LieAt(AMurimResidentActor* Person, const FTransform& Bed, double TopCm, double HullCm,
                                        double FootwardCm)
{
	const double MaxTopCm = HullCm > 0.0 ? 65.0 : 60.0;
	if (!CanAct(Person) || !Person->CanDo(EMurimResidentMove::Sleep) || !(TopCm >= 5.0 && TopCm <= MaxTopCm) ||
	    !(FootwardCm >= 0.0 && FootwardCm <= 10.0) ||
	    !(HullCm == 0.0 || (HullCm >= 5.0 && HullCm <= 60.0 && HullCm <= TopCm && TopCm - HullCm <= 15.0)))
	{
		return false;
	}
	const FMurimResidentMoves& Facts = Person->GetMoveFacts();
	const FVector Middle(Facts.FeetCm[0] + Facts.BedAheadCm, Facts.FeetCm[1] + Facts.BedRightCm, 0.0);
	const FVector Fit = Middle * MurimResidentErrands::HeightOf(*Person) + FVector(0.0, FootwardCm, 0.0);
	return SettleAt(*Person, {Bed, Fit, MurimResidentErrands::BedHalfCm, TopCm, EMurimResidentMove::Sleep, HullCm});
}

bool UMurimResidentMoveSubsystem::Eat(AMurimResidentActor* Person)
{
	const FErrand* Errand = CanAct(Person) ? Errands.Find(Person) : nullptr;
	return Errand && Errand->bOnSeat && Person->GetMoves().GetPosture() == EMurimResidentPosture::Seated &&
	       Person->Do(EMurimResidentMove::Eat);
}

bool UMurimResidentMoveSubsystem::GetUp(AMurimResidentActor* Person)
{
	return CanAct(Person) && Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing &&
	       Person->Do(EMurimResidentMove::Idle);
}

bool UMurimResidentMoveSubsystem::Work(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::Work);
}

bool UMurimResidentMoveSubsystem::Sweep(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::Sweep);
}

bool UMurimResidentMoveSubsystem::PickUp(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::PickUp);
}

bool UMurimResidentMoveSubsystem::PutDown(AMurimResidentActor* Person)
{
	return CanAct(Person) && Person->GetMoves().HoldsBundle() && DoStanding(Person, EMurimResidentMove::PutDown);
}

bool UMurimResidentMoveSubsystem::TakeOff(AMurimResidentActor* Person)
{
	return DoStanding(Person, EMurimResidentMove::TakeOff);
}

bool UMurimResidentMoveSubsystem::PutOn(AMurimResidentActor* Person)
{
	if (!CanAct(Person) || IsWalking(Person) || !Person->GetMoves().HasThingsOff() ||
	    !Person->CanDo(EMurimResidentMove::PutOn))
	{
		return false;
	}
	FErrand& Errand = Errands.FindOrAdd(Person);
	if (Person->GetMoves().GetPosture() != EMurimResidentPosture::Standing || Errand.bOnSeat)
	{
		// Off the seat first. What stands beside it is taken up there, see StepSeat.
		Errand.bFetchesThings = Person->Do(EMurimResidentMove::Idle);
		return Errand.bFetchesThings;
	}
	if (IsOnTheMove(Person))
	{
		return false;
	}
	if (Person->AreThingsNear() && Person->Do(EMurimResidentMove::PutOn))
	{
		return true;
	}
	if (!CanFetch(*Person))
	{
		return false; // Walk back to them first
	}
	FetchThings(*Person, Errand);
	return true;
}

bool UMurimResidentMoveSubsystem::CanFetch(const AMurimResidentActor& Person)
{
	const FVector Away = Person.GetThingsPlaceCm() - Person.GetActorLocation();
	return Person.GetMoves().HasThingsOff() && Person.CanDo(EMurimResidentMove::PutOn) &&
	       Away.Size2D() <= MurimResidentErrands::LastWayCm && FMath::Abs(Away.Z) <= FMurimFooting::StepCm;
}

void UMurimResidentMoveSubsystem::FetchThings(AMurimResidentActor& Person, FErrand& Errand)
{
	Errand.GoCm = Person.GetThingsPlaceCm();
	Errand.FaceYawDeg = Person.GetThingsYawDeg();
	Errand.PaceCmPerSec = 70.0;
	Errand.Then = EMurimResidentMove::PutOn;
	Errand.bFetchesThings = false;
}

bool UMurimResidentMoveSubsystem::GestureOut(AMurimResidentActor* Person, const FVector& TowardsCm)
{
	if (TowardsCm.ContainsNaN() || !DoStanding(Person, EMurimResidentMove::GestureOut))
	{
		return false;
	}
	const FVector Way = TowardsCm - Person->GetActorLocation();
	if (Way.SizeSquared2D() > 100.0)
	{
		FaceYaw(Person, Way.Rotation().Yaw - Person->GetAnim()->GetPointingYawDeg(EMurimResidentMove::GestureOut));
	}
	return true;
}

bool UMurimResidentMoveSubsystem::Salute(AMurimResidentActor* Person)
{
	using namespace MurimResidentErrands;
	if (!DoStanding(Person, EMurimResidentMove::Salute))
	{
		return false;
	}
	FVector Feet;
	if (MurimResidentMoves::KindOf(Person->GetResident().Id) == EMurimResidentKind::Householder &&
	    RoomTowards(*Person, -Person->GetActorForwardVector(), BackOffCm, Feet) > 0.8 * BackOffCm)
	{
		FErrand& Errand = Errands.FindOrAdd(Person);
		Errand.GoCm = Feet;
		Errand.PaceCmPerSec = 45.0;
	}
	return true;
}

bool UMurimResidentMoveSubsystem::Rest(AMurimResidentActor* Person)
{
	if (!CanAct(Person))
	{
		return false;
	}
	Person->Rest();
	return true;
}

bool UMurimResidentMoveSubsystem::IsAtDoor(const AMurimResidentActor& Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(&Person));
	return Errand && Errand->bAtDoor;
}

bool UMurimResidentMoveSubsystem::IsReaching(const AMurimResidentActor& Person) const
{
	return IsAtDoor(Person) && Errands.FindChecked(const_cast<AMurimResidentActor*>(&Person)).Door.IsValid();
}

namespace MurimResidentErrands
{
EMurimResidentMove MoveFor(const AMurimDoorActor& Door, bool bPull)
{
	if (Door.GetDoorVariant() == EMurimDoorVariant::SlidingLattice)
	{
		return EMurimResidentMove::DoorSlide;
	}
	return bPull ? EMurimResidentMove::DoorPull : EMurimResidentMove::DoorPush;
}

/** How far the bundle goes ahead of the body once that is turned. */
double BundleAheadCm(const AMurimResidentActor& Person, double TurnDeg)
{
	const FRotator Turn(0.0, TurnDeg, 0.0);
	double Most = 0.0;
	for (const FVector& Corner : UMurimResidentMoveSubsystem::WideCornersCm(Person))
	{
		// The body may still be on its way back from the last leaf.
		const FVector InBody =
		    Person.GetActorTransform().InverseTransformPosition(Corner - Person.GetAnim()->GetSway());
		Most = FMath::Max(Most, Turn.RotateVector(InBody).X);
	}
	return Most;
}
} // namespace MurimResidentErrands

namespace MurimResidentErrands
{
/** The corners of a thing. Its bounds are widened for what the surface may be moved by, and it ends before that. */
TArray<FVector, TInlineAllocator<8>> CornersOf(const UStaticMeshComponent* Piece, const FTransform& Place)
{
	TArray<FVector, TInlineAllocator<8>> Out;
	if (const UStaticMesh* Shape = Piece ? Piece->GetStaticMesh() : nullptr)
	{
		const FBox Wide = Shape->GetBoundingBox();
		const FVector Least = Wide.Min + Shape->GetNegativeBoundsExtension();
		const FVector Most = Wide.Max - Shape->GetPositiveBoundsExtension();
		for (int32 Corner = 0; Corner < 8; ++Corner)
		{
			Out.Add(Place.TransformPosition(FVector((Corner & 1) ? Most.X : Least.X, (Corner & 2) ? Most.Y : Least.Y,
			                                        (Corner & 4) ? Most.Z : Least.Z)));
		}
	}
	return Out;
}

const UStaticMeshComponent* OwnThing(const AMurimResidentActor& Person, bool bLeftHand)
{
	const EMurimResidentThing Thing = bLeftHand ? EMurimResidentThing::Left : EMurimResidentThing::Right;
	return Person.GetMoves().HasThingsOff() ? nullptr : Person.GetThing(Thing);
}

/** What the hand away from the leaf holds goes through it, if they face it as the door clips do. */
bool HoldsWideThing(const AMurimResidentActor& Person)
{
	const UMurimResidentAnimInstance* Anim = Person.GetAnim();
	const bool bLeads = Anim && Person.OpensWithLeft();
	const UStaticMeshComponent* Piece = Anim ? OwnThing(Person, !bLeads) : nullptr;
	const FName Hand = bLeads ? TEXT("hand_r") : TEXT("hand_l");
	FTransform Joint;
	if (!Piece || !Anim->ReadJoint(EMurimResidentMove::DoorPush, Hand, OnLeafShare, Joint))
	{
		return false;
	}
	double Most = 0.0;
	for (const FVector& Corner : CornersOf(Piece, Person.UnbindOf(Hand) * Joint))
	{
		Most = FMath::Max(Most, Corner.Y); // The mesh faces +Y
	}
	FVector Wrist(0.0, bLeads ? -12.0 : 12.0, HandHeightCm - WristBelowCm);
	const double Reach = Anim->GetReachCm(EMurimResidentMove::DoorPush, bLeads, OnLeafShare, Wrist);
	return Most * Person.GetMesh()->GetRelativeScale3D().Z >
	       FMath::Min(MostReachCm, Reach + PalmAheadCm - SpareCm) + ClearlyWideCm;
}

/** How far the thing in the hand away from the leaf goes ahead of the body, turned like that. 0 with nothing in it. */
double ThingAheadCm(const AMurimResidentActor& Person, EMurimResidentMove Move, double TurnDeg)
{
	const UMurimResidentAnimInstance* Anim = Person.GetAnim();
	const bool bLeads = Anim && Person.OpensWithLeft();
	const UStaticMeshComponent* Piece = Anim ? OwnThing(Person, !bLeads) : nullptr;
	const FName Hand = bLeads ? TEXT("hand_r") : TEXT("hand_l");
	const FRotator Turn(0.0, TurnDeg, 0.0);
	double Most = 0.0;
	// From the stance until the hand begins to go along with the leaf.
	for (const double Share : {0.0, 0.10, 0.20, OnLeafShare, 0.45})
	{
		FTransform Joint;
		if (!Piece || !Anim->ReadJoint(Move, Hand, Share, Joint))
		{
			return 0.0;
		}
		for (const FVector& Corner : CornersOf(Piece, Person.UnbindOf(Hand) * Joint))
		{
			Most = FMath::Max(Most, Turn.RotateVector(FVector(Corner.Y, -Corner.X, 0.0)).X); // The mesh faces +Y
		}
	}
	return Most * Person.GetMesh()->GetRelativeScale3D().Z;
}
} // namespace MurimResidentErrands

TArray<FVector, TInlineAllocator<8>> UMurimResidentMoveSubsystem::BundleCornersCm(const AMurimResidentActor& Person)
{
	const UStaticMeshComponent* Bundle = Person.GetThing(EMurimResidentThing::Bundle);
	return MurimResidentErrands::CornersOf(Bundle, Bundle ? Bundle->GetComponentTransform() : FTransform::Identity);
}

TArray<FVector, TInlineAllocator<8>> UMurimResidentMoveSubsystem::OwnCornersCm(const AMurimResidentActor& Person,
                                                                               bool bLeftHand)
{
	const FName Hand = bLeftHand ? TEXT("hand_l") : TEXT("hand_r");
	return MurimResidentErrands::CornersOf(MurimResidentErrands::OwnThing(Person, bLeftHand),
	                                       Person.UnbindOf(Hand) * Person.GetMesh()->GetSocketTransform(Hand));
}

bool UMurimResidentMoveSubsystem::StandsSideways(const AMurimResidentActor& Person)
{
	return Person.GetMoves().HoldsBundle() || MurimResidentErrands::HoldsWideThing(Person);
}

bool UMurimResidentMoveSubsystem::TurnsAtDoor(const AMurimResidentActor& Person)
{
	const UMurimResidentAnimInstance* Anim = Person.GetAnim();
	return Person.GetMoves().HoldsBundle() || (Anim && MurimResidentErrands::OwnThing(Person, !Person.OpensWithLeft()));
}

TArray<FVector, TInlineAllocator<8>> UMurimResidentMoveSubsystem::WideCornersCm(const AMurimResidentActor& Person)
{
	if (Person.GetMoves().HoldsBundle())
	{
		return BundleCornersCm(Person);
	}
	return TurnsAtDoor(Person) ? OwnCornersCm(Person, !Person.OpensWithLeft()) : TArray<FVector, TInlineAllocator<8>>();
}

namespace MurimResidentErrands
{
/** The hand for a leaf, and how the body has to move so that it gets there. */
struct FHandPlan
{
	EMurimResidentMove Move = EMurimResidentMove::DoorPush;
	bool bLeft = false;
	double HandUpCm = 0.0;
	double LeanCm = 0.0;  // Room for more, once the step is made
	double TurnDeg = 0.0; // Of the body to its right
	double ThingCm = 0.0; // How far a thing in the other hand then goes ahead of the body
	double ReachCm = 0.0; // From the middle of the body to a leaf that the hand still gets to
	FVector StepCm = FVector::ZeroVector;
};

/** The place of the palm and the ways ahead and to the right, for somebody in front of a closed leaf. */
struct FLeafAhead
{
	FVector Ahead = FVector::ForwardVector;
	FVector Right = FVector::RightVector;
	double OffCm = 0.0;
	double AsideCm = 0.0;

	FLeafAhead(const FVector& Feet, const AMurimDoorActor& Door, bool bLeft)
	{
		double Turned = 0.0;
		const FVector Across = Door.GetActorRightVector();
		const FVector ToPalm = Door.PalmOnLeaf(Feet, bLeft, HandHeightCm, 0.0, Turned) - Feet;
		Ahead = Across * FMath::Sign(ToPalm | Across); // They face the door by the time the hand is there
		Right = FVector(-Ahead.Y, Ahead.X, 0.0);
		OffCm = ToPalm | Ahead;
		AsideCm = ToPalm | Right;
	}

	/** To the side, so that the arm does not have to cross the body. */
	double SideStepCm(bool bLeft, bool bBundle) const
	{
		const double MostCm = bBundle ? MostAsideWithBundleCm : MostAsideCm;
		return AsideCm - (bLeft ? FMath::Clamp(AsideCm, -MostCm, 0.0) : FMath::Clamp(AsideCm, 0.0, MostCm));
	}
};

/** The step ahead that this hand needs once the body has gone SideCm to its right. */
double LacksCm(const AMurimResidentActor& Person, FHandPlan& Plan, const FLeafAhead& Leaf, double SideCm)
{
	const bool bBundle = Person.GetMoves().HoldsBundle();
	const bool bSideways = UMurimResidentMoveSubsystem::StandsSideways(Person);
	// Without the bundle the stance itself is what holds a tray.
	const EMurimResidentMove Held = bBundle ? EMurimResidentMove::PickUp : EMurimResidentMove::Idle;
	const double Turn = Plan.TurnDeg;
	FVector Wrist(0.0, Leaf.AsideCm - SideCm, HandHeightCm - WristBelowCm);
	const double Reach = Person.GetAnim()->GetReachCm(bSideways ? Held : Plan.Move, Plan.bLeft,
	                                                  bBundle ? 1.0 : (bSideways ? 0.0 : OnLeafShare), Wrist, Turn) +
	                     PalmAheadCm - SpareCm;
	Plan.HandUpCm = Wrist.Z + WristBelowCm;
	if (Reach < 0.5 * UMurimResidentAnimInstance::OutOfReachCm)
	{
		return UE_BIG_NUMBER; // No step ahead brings this hand there
	}
	// The bundle stays off the leaf, and a landing can be too close for that.
	if (bSideways)
	{
		return FMath::Max(-MostStepBackCm, Leaf.OffCm - FMath::Max(Reach, BundleAheadCm(Person, Turn) + BundleGapCm));
	}
	// So does a smaller thing, as far as the hand still gets to the leaf.
	Plan.ReachCm = FMath::Min(MostReachCm, Reach);
	const double Nearest = Plan.ThingCm > 0.0 ? FMath::Min(Plan.ReachCm, Plan.ThingCm + ThingGapCm) : 0.0;
	return FMath::Max(-MostStepBackCm,
	                  Leaf.OffCm - FMath::Clamp(Leaf.OffCm, Nearest, FMath::Max(Nearest, Plan.ReachCm)));
}
} // namespace MurimResidentErrands

double UMurimResidentMoveSubsystem::ThingTurnDeg(AMurimResidentActor& Person, const AMurimDoorActor& Door,
                                                 const FVector* ThroughCm)
{
	using namespace MurimResidentErrands;
	const FVector Feet = Person.GetActorLocation();
	FErrand& Errand = Errands.FindOrAdd(&Person);
	if (Errand.Stand.IsSet() && Errand.Stand->Door == &Door && Errand.Stand->FeetCm.Equals(Feet, 0.5))
	{
		return Errand.Stand->TurnDeg; // Nothing has changed since the last frame, and each plan sweeps the landing
	}
	const EMurimResidentMove Move = MoveFor(Door, Door.OpensTowards(Feet));
	const bool bLeft = Person.OpensWithLeft();
	const FLeafAhead Leaf(Feet, Door, bLeft);
	const FVector Through = ThroughCm ? *ThroughCm : Feet + Leaf.Ahead * 100.0;
	double Best = -UE_BIG_NUMBER;
	double Turn = 0.0;
	for (const double Deg : ThingTurnsDeg)
	{
		FHandPlan Plan;
		Plan.Move = Move;
		Plan.bLeft = bLeft;
		Plan.TurnDeg = bLeft ? Deg : -Deg;
		Plan.ThingCm = ThingAheadCm(Person, Move, Plan.TurnDeg);
		if (!PlanStep(Person, Door, Through, Plan))
		{
			continue; // No hand gets to the leaf like that
		}
		// Where they stand now counts as well, for a step back only begins with the reach.
		const double Clear = Leaf.OffCm - FMath::Max(0.0, Plan.StepCm | Leaf.Ahead) - Plan.ThingCm;
		if (Clear > Best)
		{
			Best = Clear;
			Turn = Plan.TurnDeg;
		}
		if (Clear > 0.5 * ThingGapCm && Plan.ReachCm - Plan.ThingCm > ThingGapCm + SpareReachCm)
		{
			break; // And not with an arm at full stretch
		}
	}
	if (Best > -UE_BIG_NUMBER)
	{
		Errand.Stand = FStand{&Door, Feet, Turn}; // Somebody in the way may be gone in the next frame
	}
	return Turn;
}

double UMurimResidentMoveSubsystem::DoorTurnDeg(AMurimResidentActor& Person, const AMurimDoorActor& Door,
                                                const FVector* ThroughCm)
{
	using namespace MurimResidentErrands;
	const UMurimResidentAnimInstance* Anim = Person.GetAnim();
	if (!Anim || !TurnsAtDoor(Person))
	{
		return 0.0;
	}
	if (IsAtDoor(Person) && Errands.FindChecked(&Person).TurnedTo == &Door)
	{
		return Errands.FindChecked(&Person).TurnDeg;
	}
	if (!StandsSideways(Person))
	{
		return ThingTurnDeg(Person, Door, ThroughCm);
	}
	if (!Person.GetMoves().HoldsBundle())
	{
		return Person.OpensWithLeft() ? BundleTurnDeg : -BundleTurnDeg; // The other is full
	}
	// The usual hand, unless the leaf for the other one is clearly nearer.
	constexpr double ClearlyCm = 10.0;
	const FVector Feet = Person.GetActorLocation();
	const double Left = FMath::Abs(FLeafAhead(Feet, Door, true).SideStepCm(true, true));
	const double Right = FMath::Abs(FLeafAhead(Feet, Door, false).SideStepCm(false, true));
	const bool bLeft = FMath::Abs(Left - Right) > ClearlyCm ? Left < Right : Person.OpensWithLeft();
	return bLeft ? BundleTurnDeg : -BundleTurnDeg;
}

namespace MurimResidentErrands
{
/** How far a body gets that way over clear floor. Feet ends there. */
double March(const FMurimFooting& Footing, const FVector& Way, double Cm, FVector& Feet)
{
	constexpr double PartCm = 5.0;
	double Gone = 0.0;
	while (Gone + 0.01 < Cm)
	{
		const double By = FMath::Min(PartCm, Cm - Gone);
		FVector Next = Feet + Way * By;
		if (!Footing.FloorAt(Next, Next.Z) || !Footing.Clear(Feet, Next))
		{
			break;
		}
		Feet = Next;
		Gone += By;
	}
	return Gone;
}

/** A carrier leans ahead of the feet to pull. On a paired door the free edges cross the
 * landing as they swing apart. Choose a clear step back between them, away from the closer hinge. */
FVector BackFromPair(const AMurimResidentActor& Person, const AMurimDoorActor& Door)
{
	const auto* Lane = Person.GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>();
	if (Door.GetDoorVariant() != EMurimDoorVariant::DoubleHinged || !Lane ||
	    !Lane->CurrentOrder(Person.GetPopulationId()))
	{
		return FVector::ZeroVector;
	}
	const FVector Feet = Person.GetActorLocation();
	const auto& Frame = Door.GetActorTransform();
	const FVector From = Frame.InverseTransformPosition(Feet);
	const double Half = 0.5 * Door.GetClearOpeningCm();
	const FVector Away = Door.GetActorRightVector() * FMath::Sign(From.Y);
	const FVector Across = Door.GetActorForwardVector() * FMath::Sign(Half - From.X);
	const auto Footing = FMurimFooting(*Person.GetWorld(), &Person).ForPassingPlan(Door);
	FVector Step = FVector::ZeroVector;
	double Best = 0.0;
	for (const double Side : {0.45, 0.0, 0.75, -0.45})
	{
		const FVector Way = (Away + Across * Side).GetSafeNormal2D();
		FVector To = Feet;
		const double Cm = March(Footing, Way, 33.0, To);
		const double SideCm = FMath::Abs(Frame.InverseTransformPosition(To).X - Half);
		const double Score = (To - Feet) | Away;
		if (Score - SideCm * 0.5 > Best)
		{
			Best = Score - SideCm * 0.5;
			Step = Way * Cm;
		}
	}
	return Step;
}
} // namespace MurimResidentErrands

bool UMurimResidentMoveSubsystem::FitStep(const AMurimResidentActor& Person, const AMurimDoorActor& Door,
                                          const FVector& Ahead, double ShortCm, MurimResidentErrands::FHandPlan& Plan)
{
	using namespace MurimResidentErrands;
	constexpr double HandCm = 4.0;
	const double Cm = Plan.StepCm.Size2D();
	if (Cm > MostStepInCm)
	{
		return false;
	}
	// The leaf itself is what they go to. Everything else stands in the way as it does on a walk.
	const FMurimFooting Footing = FMurimFooting(*Person.GetWorld(), &Person).ForPassingPlan(Door);
	const FVector Way = Plan.StepCm.GetSafeNormal2D();
	FVector Feet = Person.GetActorLocation();
	const double Gone = March(Footing, Way, Cm, Feet);
	FVector Leaning = Feet;
	Plan.StepCm = Way * Gone;
	Plan.LeanCm = March(Footing, Ahead, MostLeanCm, Leaning);
	if (Cm - Gone > FMath::Min(ShortCm, Plan.LeanCm + 1.0))
	{
		return false;
	}
	// The hand goes on from there, past whatever is too thin or too near the leaf to stop a body.
	double Turned = 0.0;
	const FVector Right(-Ahead.Y, Ahead.X, 0.0);
	const FVector Side = StandsSideways(Person)
	                         ? Ahead
	                         : (Right * (Plan.bLeft ? -1.0 : 1.0)).RotateAngleAxis(Plan.TurnDeg, FVector::UpVector);
	const FVector Shoulder = Feet + Side * ShoulderCm + FVector(0.0, 0.0, Plan.HandUpCm + ShoulderOverHandCm);
	const FVector Palm = Door.PalmOnLeaf(Person.GetActorLocation(), Plan.bLeft, Plan.HandUpCm, 0.0, Turned);
	return Footing.HandClear(Shoulder, Palm - Ahead * HandCm, HandCm);
}

/**
 * Straight up to the leaf, and to the side where the arm would have to cross the body. Where a landing lies to the
 * side, something often stands before the door. Then the step goes some of the way, or all of it, along the route
 * through.
 */
bool UMurimResidentMoveSubsystem::PlanStep(const AMurimResidentActor& Person, const AMurimDoorActor& Door,
                                           const FVector& ThroughCm, MurimResidentErrands::FHandPlan& Plan)
{
	using namespace MurimResidentErrands;
	const FVector Feet = Person.GetActorLocation();
	const FLeafAhead Leaf(Feet, Door, Plan.bLeft);
	const FVector Way = (ThroughCm - Feet).GetSafeNormal2D();
	const double Slant = (Way | Leaf.Right) / FMath::Max(0.3, Way | Leaf.Ahead);
	const bool bSideways = StandsSideways(Person);
	const double Straight = Leaf.SideStepCm(Plan.bLeft, bSideways);
	const int32 Parts = bSideways ? 16 : 4; // An arm to the side has less to spare
	struct FAccept
	{
		double ShortCm;
		double LeanCm;
	};
	// A step that comes all the way and leaves room to lean first, then one that only comes all the way. One that is
	// cut short leaves the rest to a lean, for which a bundle has less room.
	for (const FAccept& Accept : {FAccept{1.0, 0.0}, FAccept{LeanForStepCm, 0.0}})
	{
		for (int32 Part = 0; Part <= Parts; ++Part)
		{
			const double Share = static_cast<double>(Part) / Parts;
			double SideCm = Straight;
			double Lacks = LacksCm(Person, Plan, Leaf, SideCm);
			for (int32 Pass = 0; Pass < 2 && Part > 0; ++Pass)
			{
				SideCm = FMath::Lerp(Straight, Slant * FMath::Min(Lacks, Leaf.OffCm), Share);
				Lacks = LacksCm(Person, Plan, Leaf, SideCm);
			}
			Plan.StepCm = Leaf.Ahead * Lacks + Leaf.Right * SideCm;
			if (FitStep(Person, Door, Leaf.Ahead, Accept.ShortCm, Plan) && Plan.LeanCm >= Accept.LeanCm)
			{
				return true;
			}
		}
	}
	return false;
}

namespace MurimResidentErrands
{
double PaceFor(bool bSideways)
{
	return bSideways ? SidewaysCmPerSec : StepInCmPerSec;
}

/** Nobody hurries with a full tray. */
double StepSecFor(const AMurimResidentActor& Person, bool bSideways)
{
	return bSideways && !Person.GetMoves().HoldsBundle() ? TrayStepSec : QuickStepSec;
}
} // namespace MurimResidentErrands

/** A new obstacle may change which way a carrier must turn while waiting at the door. */
bool UMurimResidentMoveSubsystem::CheckDoorTurn(AMurimResidentActor& Person, const AMurimDoorActor& Door,
                                                const FVector* ThroughCm, MurimResidentErrands::FHandPlan& Plan)
{
	constexpr double SameTurnDeg = 1.0;
	TOptional<FStand> Stood;
	if (FErrand* Waiting = Errands.Find(&Person))
	{
		Swap(Stood, Waiting->Stand);
	}
	Plan.TurnDeg = DoorTurnDeg(Person, Door, ThroughCm);
	return !Stood.IsSet() || Stood->Door != &Door || !Stood->FeetCm.Equals(Person.GetActorLocation(), 0.5) ||
	       FMath::Abs(Stood->TurnDeg - Plan.TurnDeg) <= SameTurnDeg;
}

double UMurimResidentMoveSubsystem::UseDoor(AMurimResidentActor* Person, AMurimDoorActor* Door,
                                            const FVector* ThroughCm)
{
	using namespace MurimResidentErrands;
	if (!CanAct(Person) || !IsValid(Door) || Door->GetDoorModel().GetOpenAmount01() > 0.0 ||
	    !Person->GetMoves().CanLeave())
	{
		return 0.0; // Nobody gets up or puts something away for a hand on a door
	}
	const FErrand* Before = Errands.Find(Person);
	if (Before && Before->HandWeight > 0.0)
	{
		return 0.0; // The arm is still coming back from the last one
	}
	Person->PrepareThings();
	const bool bSideways = StandsSideways(*Person);
	const FVector Feet = Person->GetActorLocation();
	FHandPlan Plan;
	Plan.Move = MoveFor(*Door, Door->OpensTowards(Feet));
	if (!CheckDoorTurn(*Person, *Door, ThroughCm, Plan))
	{
		return 0.0;
	}
	Plan.bLeft = bSideways ? Plan.TurnDeg > 0.0 : Person->OpensWithLeft();
	Plan.ThingCm = bSideways ? 0.0 : ThingAheadCm(*Person, Plan.Move, Plan.TurnDeg);
	const FVector Through = ThroughCm ? *ThroughCm : Feet + FLeafAhead(Feet, *Door, Plan.bLeft).Ahead * 100.0;
	if (!PlanStep(*Person, *Door, Through, Plan) ||
	    (!bSideways && !(Person->CanDo(Plan.Move) && Person->Do(Plan.Move))))
	{
		return 0.0;
	}
	return StartReach(Person, Door, Plan, bSideways);
}

double UMurimResidentMoveSubsystem::StartReach(AMurimResidentActor* Person, AMurimDoorActor* Door,
                                               const MurimResidentErrands::FHandPlan& Plan, bool bSideways)
{
	using namespace MurimResidentErrands;
	FErrand& Errand = Errands.FindOrAdd(Person);
	Errand.Door = Door;
	Errand.bPulls = Door->OpensTowards(Person->GetActorLocation());
	Errand.PullBackCm = Errand.bPulls ? BackFromPair(*Person, *Door) : FVector::ZeroVector;
	Errand.DoorSec = 0.0;
	Errand.HandWeight = 0.0;
	Errand.LeanCm = 0.0;
	Errand.bShort = false;
	Errand.bAtDoor = true;
	const auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>();
	Errand.bLaneReach = Lane && Lane->CurrentOrder(Person->GetPopulationId());
	Errand.bLeftHand = Plan.bLeft;
	Errand.TurnDeg = Plan.TurnDeg;
	Errand.TurnedTo = Door;
	FMurimResidentReach Reach; // Which hand it is, before that has begun to move
	Reach.bLeft = Plan.bLeft;
	Person->GetAnim()->SetReach(Reach);
	Errand.HandUpCm = Plan.HandUpCm;
	Errand.RoomCm = Plan.LeanCm;
	// Up to the leaf and back out of its swing. The body's place on the route stays the same.
	Errand.ReachSec = HandSec + Plan.StepCm.Size() / PaceFor(bSideways);
	if (!bSideways)
	{
		const double Contact = OnLeafShare * Person->GetAnim()->GetLengthSec(Plan.Move);
		if (Errand.bLaneReach)
		{
			// Show the whole reach, including the weight shift before the arm comes up.
			Errand.ReachSec = FMath::Max(Errand.ReachSec, Contact);
		}
		else
		{
			Person->SkipTo(FMath::Max(0.0, Contact - Errand.ReachSec));
		}
	}
	Errand.SwayCm = Plan.StepCm;
	Person->GetAnim()->SetSway(Errand.SwayCm, Errand.StepInSec());
	Person->GetAnim()->SetStepSeconds(StepSecFor(*Person, bSideways));
	return Errand.ReachSec;
}

FVector UMurimResidentMoveSubsystem::ClearPlace(const AMurimResidentActor& Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(&Person));
	if (Errand && Errand->Seat.IsSet() && (Errand->bOnSeat || !Errand->Then.IsSet()))
	{
		return Errand->Seat->CameFromCm;
	}
	if (Errand && Errand->BackCm.IsSet())
	{
		return Errand->BackCm.GetValue();
	}
	return Errand && Errand->GoCm.IsSet() ? Errand->GoCm.GetValue() : Person.GetActorLocation();
}

bool UMurimResidentMoveSubsystem::GetClear(AMurimResidentActor& Person)
{
	FErrand* Errand = Errands.Find(&Person);
	if (Errand && Errand->bOnSeat)
	{
		Person.Do(EMurimResidentMove::Idle);
		return false;
	}
	if (IsOnTheMove(&Person))
	{
		return false;
	}
	const bool bTried = Errand && Errand->bTriedToFetch;
	if (bTried || !Person.WantsThings() || Person.AreThingsNear() || !CanFetch(Person))
	{
		return true;
	}
	FErrand& Way = Errands.FindOrAdd(&Person);
	Way.bTriedToFetch = true; // Whoever cannot get there goes without
	Way.BackCm = Person.GetActorLocation();
	FetchThings(Person, Way);
	return false;
}

void UMurimResidentMoveSubsystem::CancelReach(const AMurimResidentActor* Person)
{
	if (FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(Person)))
	{
		Errand->Door.Reset();
		Errand->Stand.Reset();
	}
}

bool UMurimResidentMoveSubsystem::IsHandShort(const AMurimResidentActor& Person) const
{
	const FErrand* Errand = Errands.Find(const_cast<AMurimResidentActor*>(&Person));
	return Errand && Errand->bShort;
}

void UMurimResidentMoveSubsystem::ForgetAll()
{
	for (auto& Pair : Errands)
	{
		if (AMurimResidentActor* Person = Pair.Key.Get())
		{
			const FMurimResidentSpec& Home = Person->GetResident();
			Person->SetActorLocationAndRotation(FVector(Home.FeetCm.X, Home.FeetCm.Y, Home.FeetCm.Z),
			                                    FRotator(0.0, Home.YawDeg, 0.0));
		}
	}
	Errands.Reset();
	const auto* Cast = GetWorld() ? GetWorld()->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	for (AMurimResidentActor* Person : Cast ? Cast->GetResidents() : TArray<TObjectPtr<AMurimResidentActor>>())
	{
		if (IsValid(Person))
		{
			Person->ResetMoves();
		}
	}
}
