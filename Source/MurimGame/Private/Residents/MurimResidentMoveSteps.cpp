#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "World/MurimDoorActor.h"

/** One frame of the errands that UMurimResidentMoveSubsystem has accepted. */
namespace MurimResidentErrandSteps
{
constexpr double TurnDegPerSec = 120.0;
constexpr double FrailTurnDegPerSec = 75.0;
constexpr double TurnEase = 480.0; // Degrees per second, each second
constexpr double WayEase = 260.0;  // Centimetres per second, each second
constexpr double StuckLimitSec = 0.6;
constexpr double LeaveLimitSec = 8.0; // At a seat, for the way off it to come free
constexpr double SwayBackSec = 0.55;
constexpr double BackOffCm = 40.0; // From a leaf that swings towards the thing in their hand
constexpr double BackOffSec = 0.25;
constexpr double BackOffCmPerSec = 340.0;
constexpr double DoorBackSec = 0.30;
constexpr double UsualStepSec = 0.30;
constexpr double ShoulderOverHandCm = 33.0;
constexpr double MostReachCm = 74.0; // Further from the shoulder the palm lets go
constexpr double LetGoTurned = 0.55;
constexpr double AlmostStraight = 0.97;
constexpr double WristBelowCm = 6.0;
constexpr double FollowCm = 3.0;   // A leaf that is pushed goes that far in its first frames, and the arm goes along
constexpr double HeadGapCm = 13.0; // From the middle of the head to the palm on the leaf
constexpr double TouchCm = 1.0;
constexpr double KnuckleCm = 4.0; // Further off only the fingertips touch, from an arm at full stretch
constexpr double HandFadeSec = 0.18;
constexpr double SeatTopCm = 47.0; // As in the clips
constexpr double BedTopCm = 47.5;
constexpr double SeatedBodyCm = 130.0;
constexpr double LyingBodyCm = 70.0;
constexpr double MostSettleSec = 1.2;

/** Up to the top speed, and down again in time for the end. */
double Eased(double Speed, double Left, double Most, double Ease, double DeltaSeconds)
{
	const double Brakes = FMath::Sqrt(2.0 * Ease * FMath::Max(0.0, Left));
	return FMath::Min3(Speed + Ease * DeltaSeconds, Most, FMath::Max(Brakes, 0.05 * Most));
}

bool IsInBed(EMurimResidentMove Move)
{
	return Move == EMurimResidentMove::LieDown || Move == EMurimResidentMove::Sleep ||
	       Move == EMurimResidentMove::GetUp;
}
} // namespace MurimResidentErrandSteps

bool UMurimResidentMoveSubsystem::StepTurn(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	if (!Errand.FaceYawDeg.IsSet())
	{
		return true;
	}
	const double Yaw = Person.GetActorRotation().Yaw;
	const double Left = FMath::FindDeltaAngleDegrees(Yaw, Errand.FaceYawDeg.GetValue());
	const double Most = Person.GetGait() == EMurimResidentMove::Frail ? FrailTurnDegPerSec : TurnDegPerSec;
	Errand.YawSpeed = Eased(Errand.YawSpeed, FMath::Abs(Left), Most, TurnEase, DeltaSeconds);
	const double By = FMath::Min(FMath::Abs(Left), Errand.YawSpeed * DeltaSeconds) * FMath::Sign(Left);
	Person.SetActorRotation(FRotator(0.0, Yaw + By, 0.0));
	if (FMath::Abs(Left - By) < 0.01)
	{
		Errand.FaceYawDeg.Reset();
		Errand.YawSpeed = 0.0;
	}
	Person.GetAnim()->SetWayAhead(
	    Errand.GoCm.IsSet() ? FVector::Dist2D(Errand.GoCm.GetValue(), Person.GetActorLocation()) : 0.0, Left - By);
	return !Errand.FaceYawDeg.IsSet();
}

void UMurimResidentMoveSubsystem::GiveUp(FErrand& Errand)
{
	Errand.GoCm.Reset();
	Errand.FaceYawDeg.Reset();
	Errand.Then.Reset();
	Errand.BackCm.Reset();
	Errand.Seat.Reset();
	Errand.StuckSec = 0.0;
	Errand.YawSpeed = 0.0;
}

bool UMurimResidentMoveSubsystem::FindExit(const AMurimResidentActor& Person, const FSeat& Seat, FVector& OutFeet)
{
	constexpr double PartCm = 5.0;
	const FMurimFooting Open(*Person.GetWorld(), &Person);
	FMurimFooting Leaving(Open);
	Leaving.IgnoreFurniture(Seat.MiddleCm, Seat.HalfCm, Seat.YawDeg, Seat.TopCm);
	for (const double Cm : {60.0, 90.0, 120.0})
	{
		for (int32 Way = 0; Way < 8; ++Way)
		{
			const FVector Step = FRotator(0.0, Person.GetActorRotation().Yaw + 45.0 * Way, 0.0).Vector() * PartCm;
			FVector Feet = Person.GetActorLocation();
			double Gone = 0.0;
			for (; Gone + 0.01 < Cm; Gone += PartCm)
			{
				FVector Next = Feet + Step;
				if (!Leaving.FloorAt(Next, Next.Z) || !Leaving.Clear(Feet, Next))
				{
					break;
				}
				Feet = Next;
			}
			if (Gone + 0.01 >= Cm && Open.CanStand(Feet))
			{
				OutFeet = Feet;
				return true;
			}
		}
	}
	return false;
}

/** Whoever stands at a seat waits a while for the way off it, then takes another. Everybody else gives up and stays. */
void UMurimResidentMoveSubsystem::StepStuck(const AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	Errand.SpeedCmPerSec = 0.0;
	Errand.StuckSec += DeltaSeconds;
	Person.GetAnim()->SetWayAhead(0.0, 0.0);
	const bool bLeavesSeat = Errand.Seat.IsSet() && !Errand.Then.IsSet();
	if (Errand.StuckSec <= (bLeavesSeat ? LeaveLimitSec : StuckLimitSec))
	{
		return;
	}
	FVector Exit;
	if (bLeavesSeat && !Errand.bOtherExit && FindExit(Person, Errand.Seat.GetValue(), Exit))
	{
		Errand.bOtherExit = true;
		Errand.StuckSec = 0.0;
		Errand.Seat->CameFromCm = Exit;
		Errand.GoCm = Exit;
		return;
	}
	GiveUp(Errand); // A walk that was asked for finds its own way from here, or is Blocked
}

/** Straight over clear floor. Somebody in the way stops it, and after a moment the errand is given up. */
bool UMurimResidentMoveSubsystem::StepWay(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	if (!Errand.GoCm.IsSet())
	{
		return true;
	}
	const FVector Here = Person.GetActorLocation();
	const FVector Goal = Errand.GoCm.GetValue();
	const double Left = FVector::Dist2D(Goal, Here);
	Errand.SpeedCmPerSec = Eased(Errand.SpeedCmPerSec, Left, Errand.PaceCmPerSec, WayEase, DeltaSeconds);
	const double By = FMath::Min(Left, Errand.SpeedCmPerSec * DeltaSeconds);
	FVector Next = By >= Left ? Goal : Here + (Goal - Here).GetSafeNormal2D() * By;
	FMurimFooting Footing(*Person.GetWorld(), &Person);
	if (Errand.Seat.IsSet())
	{
		Footing.IgnoreFurniture(Errand.Seat->MiddleCm, Errand.Seat->HalfCm, Errand.Seat->YawDeg, Errand.Seat->TopCm);
	}
	Next.Z = Here.Z;
	if (!Footing.FloorAt(Next, Next.Z) || !Footing.Clear(Here, Next))
	{
		StepStuck(Person, Errand, DeltaSeconds);
		return false;
	}
	Errand.StuckSec = 0.0;
	Person.SetActorLocation(Next);
	if (By >= Left)
	{
		Errand.GoCm.Reset();
		Errand.SpeedCmPerSec = 0.0;
	}
	Person.GetAnim()->SetWayAhead(Left - By, 0.0);
	return !Errand.GoCm.IsSet();
}

void UMurimResidentMoveSubsystem::StepSway(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	if (Errand.SwaySec <= 0.0)
	{
		return;
	}
	const double Before = Errand.SwaySec;
	Errand.SwaySec -= DeltaSeconds;
	if (Before > SwayBackSec && Errand.SwaySec <= SwayBackSec)
	{
		Person.GetAnim()->SetSway(FVector::ZeroVector, SwayBackSec);
	}
	if (Errand.SwaySec <= 0.0)
	{
		Errand.SwaySec = 0.0;
		Person.GetAnim()->SetStepSeconds(UsualStepSec);
	}
}

/** The hand as it was last drawn does not touch the leaf yet. */
bool UMurimResidentMoveSubsystem::IsShort(const AMurimResidentActor& Person, const FErrand& Errand,
                                          const AMurimDoorActor& Door)
{
	using namespace MurimResidentErrandSteps;
	double Turned = 0.0;
	const FVector Feet = Person.GetActorLocation();
	const FVector Palm = Door.PalmOnLeaf(Feet, Errand.bLeftHand, Errand.HandUpCm, 0.0, Turned);
	const FVector Away = Door.LeafNormal(Feet, Errand.bLeftHand, Turned);
	const USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const FVector Knuckle = Mesh.GetBoneLocation(Errand.bLeftHand ? TEXT("middle_01_l") : TEXT("middle_01_r"));
	const FVector Tip = Mesh.GetBoneLocation(Errand.bLeftHand ? TEXT("middle_03_l") : TEXT("middle_03_r"));
	const double Off = (Knuckle - Palm) | Away;
	return FMath::Min(Off, (Tip - Palm) | Away) > TouchCm || Off > KnuckleCm;
}

/** What the drawn arm still lacks once the lean under way is over, the body leans in further. */
void UMurimResidentMoveSubsystem::LeanIn(const AMurimResidentActor& Person, FErrand& Errand, const FVector& Palm,
                                         const FVector& Ahead)
{
	using namespace MurimResidentErrandSteps;
	if (Errand.DoorSec < 0.3 * Errand.ReachSec)
	{
		return; // The clip is still bringing the arm up
	}
	const USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const auto Joint = [&](const TCHAR* Name)
	{ return Mesh.GetBoneLocation(FName(FString(Name) + (Errand.bLeftHand ? TEXT("_l") : TEXT("_r")))); };
	const FVector Shoulder = Joint(TEXT("upperarm"));
	const FVector Elbow = Joint(TEXT("lowerarm"));
	const double Arm = AlmostStraight * (FVector::Dist(Shoulder, Elbow) + FVector::Dist(Elbow, Joint(TEXT("hand"))));
	const FVector Coming = Errand.SwayCm - Person.GetAnim()->GetSway();
	const FVector Way = Palm - FVector(0.0, 0.0, WristBelowCm) - (Shoulder + Coming);
	const double Far = Way | Ahead;
	const double Off = (Way - Ahead * Far).SizeSquared();
	const double Lacks = Far - FMath::Sqrt(FMath::Max(0.0, Arm * Arm - Off)) + (Errand.bPulls ? 0.0 : FollowCm);
	// Somebody who stoops has the head far ahead of the shoulders. It stays clear of the leaf, whatever the arm lacks.
	double Gap = FMath::Min((Palm - Mesh.GetBoneLocation(TEXT("head")) - Coming) | Ahead,
	                        (Palm - Mesh.GetBoneLocation(TEXT("spine_05")) - Coming) | Ahead);
	for (const FVector& Corner : WideCornersCm(Person))
	{
		// It may touch the leaf but not go into it.
		Gap = FMath::Min(Gap, HeadGapCm + ((Palm - Corner - Coming) | Ahead));
	}
	const double More =
	    FMath::Min(FMath::Clamp(Lacks, 0.0, FMath::Max(0.0, Errand.RoomCm - Errand.LeanCm)), Gap - HeadGapCm);
	if (FMath::Abs(More) > 0.1)
	{
		Errand.LeanCm += More;
		Errand.SwayCm += Ahead * More;
		Person.GetAnim()->SetSway(Errand.SwayCm, 0.33 * Errand.ReachSec);
	}
}

/** The door is gone, or the walk that wanted it. The arm lets go where it is, and the body comes back over the feet. */
void UMurimResidentMoveSubsystem::FadeHand(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	Errand.bShort = false;
	Errand.HandWeight -= DeltaSeconds / HandFadeSec;
	if (Errand.HandWeight <= 0.0)
	{
		LeaveDoor(Person, Errand);
	}
	FMurimResidentReach Reach = Person.GetAnim()->GetReach();
	Reach.Weight = FMath::SmoothStep(0.0, 1.0, Errand.HandWeight);
	Person.GetAnim()->SetReach(Reach);
}

void UMurimResidentMoveSubsystem::BackOff(AMurimResidentActor& Person, FErrand& Errand, const FVector& Away)
{
	using namespace MurimResidentErrandSteps;
	FVector Feet;
	const FVector Way = Away.GetSafeNormal2D();
	Errand.SwayCm = Way * RoomTowards(Person, Way, BackOffCm, Feet);
	Errand.bBacksOff = true;
	// After a long step up to the leaf this takes longer, or the feet would be whipped along.
	const double Cm = FVector::Dist2D(Errand.SwayCm, Person.GetAnim()->GetSway());
	Person.GetAnim()->SetSway(Errand.SwayCm, FMath::Max(BackOffSec, Cm / BackOffCmPerSec));
	Person.GetAnim()->SetStepSeconds(FMath::Max(UsualStepSec, Cm / BackOffCmPerSec));
}

void UMurimResidentMoveSubsystem::StepBackOff(AMurimResidentActor& Person, FErrand& Errand)
{
	using namespace MurimResidentErrandSteps;
	const AMurimDoorActor* Door = Errand.TurnedTo.Get();
	if (!Errand.bBacksOff || (Door && Door->GetDoorModel().IsMoving()))
	{
		return;
	}
	Errand.bBacksOff = false;
	if (Errand.SwaySec <= 0.0) // A stumble has a lean of its own
	{
		Errand.SwayCm = FVector::ZeroVector;
		Person.GetAnim()->SetSway(FVector::ZeroVector, DoorBackSec);
		Person.GetAnim()->SetStepSeconds(UsualStepSec);
	}
}

void UMurimResidentMoveSubsystem::LeaveDoor(AMurimResidentActor& Person, FErrand& Errand)
{
	using namespace MurimResidentErrandSteps;
	Errand.HandWeight = 0.0;
	Errand.bShort = false;
	Errand.Door.Reset();
	Errand.Stand.Reset();
	Errand.bAtDoor = false;
	if (Errand.SwaySec <= 0.0 && !Errand.bBacksOff) // A stumble has a lean of its own
	{
		Errand.SwayCm = FVector::ZeroVector;
		Person.GetAnim()->SetSway(FVector::ZeroVector, DoorBackSec);
		Person.GetAnim()->SetStepSeconds(UsualStepSec);
	}
}

/** Until the leaf has come far enough round, or further away than the arm goes. */
bool UMurimResidentMoveSubsystem::Holds(const AMurimResidentActor& Person, const FErrand& Errand, const FVector& Palm,
                                        double Turned, bool bMoves)
{
	using namespace MurimResidentErrandSteps;
	const FVector Shoulder = Person.GetActorLocation() + Person.GetAnim()->GetSway() +
	                         FVector(0.0, 0.0, Errand.HandUpCm + ShoulderOverHandCm) +
	                         Person.GetActorRightVector() * (Errand.bLeftHand ? -18.0 : 18.0);
	return Turned < LetGoTurned && Errand.DoorSec < Errand.ReachSec + MostLateSec + 1.2 &&
	       (!bMoves || FVector::Dist(Palm, Shoulder) < MostReachCm);
}

/** The palm comes to the leaf, goes along with it and lets go before the arm is stretched out. */
void UMurimResidentMoveSubsystem::StepHand(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	if (!Errand.bAtDoor)
	{
		return;
	}
	const AMurimDoorActor* Door = Errand.Door.Get();
	if (!Door)
	{
		FadeHand(Person, Errand, DeltaSeconds);
		return;
	}
	Errand.DoorSec += DeltaSeconds;
	double Turned = 0.0;
	// The leaf starts in this very frame once the hand has had its time.
	const double Late = Errand.DoorSec - Errand.ReachSec + UE_KINDA_SMALL_NUMBER;
	// Only a touch lets the leaf go. Out of sight there is no arm to look at, and the time alone counts.
	Errand.bShort = Person.GetAnim()->IsPosed() && IsShort(Person, Errand, *Door);
	const bool bMoves = Door->GetDoorModel().IsMoving() || (Late >= 0.0 && !Errand.bShort);
	const bool bStarts = bMoves && !Door->GetDoorModel().IsMoving(); // The door is told to be gentle in a moment
	const double Share = bStarts && Errand.bPulls ? AMurimDoorActor::SlowShare : 1.0;
	const FVector Palm = Door->PalmOnLeaf(Person.GetActorLocation(), Errand.bLeftHand, Errand.HandUpCm,
	                                      bMoves ? DeltaSeconds * Share : 0.0, Turned);
	const FVector Away = Door->LeafNormal(Person.GetActorLocation(), Errand.bLeftHand, Turned);
	if (!bMoves)
	{
		LeanIn(Person, Errand, Palm, -Away);
	}
	else if (Errand.bPulls && TurnsAtDoor(Person) && !Person.GetMoves().HoldsBundle())
	{
		if (!Errand.bBacksOff)
		{
			BackOff(Person, Errand, Away);
		}
	}
	else if (!Errand.SwayCm.IsZero())
	{
		Person.GetAnim()->SetSway(FVector::ZeroVector, DoorBackSec);
		Errand.SwayCm = FVector::ZeroVector;
	}
	const bool bHolds = Holds(Person, Errand, Palm, Turned, bMoves);
	Errand.HandWeight = bHolds ? FMath::Min(1.0, Errand.HandWeight + DeltaSeconds / FMath::Max(0.05, Errand.ReachSec))
	                           : Errand.HandWeight - DeltaSeconds / HandFadeSec;
	FMurimResidentReach Reach;
	Reach.bLeft = Errand.bLeftHand;
	if (Errand.HandWeight <= 0.0)
	{
		LeaveDoor(Person, Errand);
	}
	Reach.Weight = FMath::SmoothStep(0.0, 1.0, Errand.HandWeight);
	Reach.Normal = Person.GetMesh()->GetComponentTransform().InverseTransformVectorNoScale(Away);
	Reach.PalmCm = Person.GetMesh()->GetComponentTransform().InverseTransformPosition(Palm);
	Person.GetAnim()->SetReach(Reach);
}

namespace MurimResidentErrandSteps
{
/** How high the hero meets somebody who sits or lies, 0 for the full height. */
double BodyOver(const AMurimResidentActor& Person, double TopCm)
{
	const EMurimResidentPosture Posture = Person.GetMoves().GetPosture();
	if (Posture == EMurimResidentPosture::Standing)
	{
		return 0.0;
	}
	const bool bLies = Posture == EMurimResidentPosture::Lying && !Person.GetMoveFacts().bDoze;
	return bLies ? TopCm + 0.5 * LyingBodyCm : SeatedBodyCm;
}
} // namespace MurimResidentErrandSteps

/** The height of the real seat, the cloth on it and a body that the hero meets lower down. */
void UMurimResidentMoveSubsystem::StepSeat(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	const EMurimResidentMove Move = Person.GetMoves().GetMove();
	const EMurimResidentPosture Posture = Person.GetMoves().GetPosture();
	const bool bOn =
	    Errand.Seat.IsSet() && (Posture != EMurimResidentPosture::Standing || Person.GetMoves().IsGoingToSit());
	if (!bOn && !Errand.bOnSeat)
	{
		return;
	}
	if (bOn)
	{
		const double ClipTopCm = (IsInBed(Move) ? BedTopCm : SeatTopCm) * Person.GetMesh()->GetRelativeScale3D().Z;
		const double Lift = Errand.Seat->TopCm - ClipTopCm;
		Errand.SeatLiftCm =
		    Errand.bOnSeat ? FMath::FInterpConstantTo(Errand.SeatLiftCm, Lift, DeltaSeconds, 5.0) : Lift;
		const bool bShows = Posture != EMurimResidentPosture::Standing || Move == EMurimResidentMove::SitDown ||
		                    Move == EMurimResidentMove::LieDown;
		if (bShows && !Errand.bSeatShown)
		{
			Person.SetSeatTop(Errand.Seat->MiddleCm, Errand.Seat->HalfCm, Errand.Seat->YawDeg);
		}
		Errand.bSeatShown = bShows;
		Errand.bOnSeat = true;
		// The crouch over their things before it is as low as a seat, but it is on the floor.
		Person.GetAnim()->SetSeatLift(bShows ? Errand.SeatLiftCm : 0.0);
		Person.SetBodyHeight(BodyOver(Person, Errand.Seat->TopCm));
		return;
	}
	LeaveSeat(Person, Errand);
}

/** Up from it: whatever was set down beside it comes along, and then clear of it. */
void UMurimResidentMoveSubsystem::LeaveSeat(AMurimResidentActor& Person, FErrand& Errand)
{
	if (Errand.bSeatShown)
	{
		Person.SetSeatTop(FVector::ZeroVector, FVector2D::ZeroVector, 0.0);
		Errand.bSeatShown = false;
	}
	Person.SetBodyHeight(0.0);
	Person.GetAnim()->SetSeatLift(0.0);
	if (Person.GetMoves().IsBusy())
	{
		return; // Still taking something up beside the seat
	}
	// What was set down here is taken up here. From where the way begins it would be out of reach.
	if (Person.WantsThings() && Person.AreThingsNear() && Person.Do(EMurimResidentMove::PutOn))
	{
		return;
	}
	// Clear of the seat again, or no route could begin here.
	Errand.bOnSeat = false;
	Errand.GoCm = Errand.Seat->CameFromCm;
	Errand.FaceYawDeg.Reset();
	Errand.Then.Reset();
}

/** Once the way is behind them: sit, lie or take up what they came for, and go back if a walk begins elsewhere. */
void UMurimResidentMoveSubsystem::StepArrival(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	Errand.SettleSec += DeltaSeconds;
	// Nobody sees the feet of somebody who is not drawn, and those do not step either.
	const bool bSettled = Person.GetAnim()->GetPlayer().GetSteps().IsSettled() || Errand.SettleSec > MostSettleSec;
	if (!bSettled || Person.GetMoves().HoldsStill() || Errand.bOnSeat)
	{
		return;
	}
	if (Errand.Then.IsSet())
	{
		const EMurimResidentMove Then = Errand.Then.GetValue();
		Errand.Then.Reset();
		if (!Person.Do(Then))
		{
			Errand.Seat.Reset();
		}
		return;
	}
	if (Errand.bFetchesThings)
	{
		Errand.bFetchesThings = false;
		if (CanFetch(Person))
		{
			FetchThings(Person, Errand);
		}
	}
	else if (Errand.BackCm.IsSet())
	{
		Errand.GoCm = Errand.BackCm;
		Errand.BackCm.Reset();
	}
	else if (!Person.GetMoves().IsGoingToSit())
	{
		Errand.Seat.Reset(); // Off the seat and clear of it
	}
}

void UMurimResidentMoveSubsystem::StepPerson(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds) const
{
	Errand.bTriedToFetch &= Person.GetMoves().HasThingsOff();
	// Nobody slides along while they get up, have a load in their hands or catch themselves.
	if (!Person.GetMoves().HoldsStill() && Errand.SwaySec <= 0.0)
	{
		const bool bHadErrand = Errand.GoCm.IsSet() || Errand.FaceYawDeg.IsSet();
		if (bHadErrand && MurimResidentMoves::IsGait(Person.GetMoves().GetMove()))
		{
			Person.SetWalkingSpeed(0.0); // These few steps are the feet's own
		}
		const bool bThere = StepWay(Person, Errand, DeltaSeconds);
		const bool bTurned = StepTurn(Person, Errand, DeltaSeconds);
		if (bHadErrand && bThere && bTurned)
		{
			Person.GetAnim()->SetWayAhead(0.0, 0.0);
			Person.ReadShelter(GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>());
			Errand.SettleSec = 0.0;
		}
		if (bThere && bTurned)
		{
			StepArrival(Person, Errand, DeltaSeconds);
		}
	}
	StepSway(Person, Errand, DeltaSeconds);
	StepHand(Person, Errand, DeltaSeconds);
	StepBackOff(Person, Errand);
	StepSeat(Person, Errand, DeltaSeconds);
}
