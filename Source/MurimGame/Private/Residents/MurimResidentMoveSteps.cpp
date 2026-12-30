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
constexpr double AtSeatCm = 45.0; // Nearer than this the seat itself touches the body's round
constexpr double SwayBackSec = 0.55;
constexpr double DoorBackSec = 0.30;
constexpr double UsualStepSec = 0.30;
constexpr double ShoulderOverHandCm = 33.0;
constexpr double MostReachCm = 74.0; // Further from the shoulder the palm lets go
constexpr double LetGoTurned = 0.55;
constexpr double AlmostStraight = 0.97;
constexpr double WristBelowCm = 6.0;
constexpr double MostLeanCm = 14.0;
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
	const FMurimFooting Footing(*Person.GetWorld(), &Person);
	Next.Z = Here.Z;
	const bool bNearSeat = Errand.Seat.IsSet() && FVector::Dist2D(Next, Errand.Seat->MiddleCm) < AtSeatCm + 60.0;
	if (!Footing.FloorAt(Next, Next.Z))
	{
		Next.Z = By >= Left ? Goal.Z : Here.Z;
	}
	if (!bNearSeat && !Footing.Clear(Here, Next))
	{
		Errand.SpeedCmPerSec = 0.0;
		Errand.StuckSec += DeltaSeconds;
		Person.GetAnim()->SetWayAhead(0.0, 0.0);
		if (Errand.StuckSec > StuckLimitSec)
		{
			Errand.GoCm.Reset();
			Errand.Then.Reset();
			Errand.StuckSec = 0.0;
		}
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

/** What the drawn arm still lacks once the lean under way is over, the body leans in further. */
void UMurimResidentMoveSubsystem::LeanIn(const AMurimResidentActor& Person, FErrand& Errand, const FVector& Palm,
                                         const FVector& Ahead)
{
	using namespace MurimResidentErrandSteps;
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
	const double Lacks = Far - FMath::Sqrt(FMath::Max(0.0, Arm * Arm - Off));
	const double More = FMath::Clamp(Lacks, 0.0, MostLeanCm - Errand.LeanCm);
	if (More > 0.1)
	{
		Errand.LeanCm += More;
		Errand.SwayCm += Ahead * More;
		Person.GetAnim()->SetSway(Errand.SwayCm, 0.33 * Errand.ReachSec);
	}
}

/** The palm comes to the leaf, goes along with it and lets go before the arm is stretched out. */
void UMurimResidentMoveSubsystem::StepHand(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds)
{
	using namespace MurimResidentErrandSteps;
	AMurimDoorActor* Door = Errand.Door.Get();
	if (!Door)
	{
		return;
	}
	Errand.DoorSec += DeltaSeconds;
	const FVector Feet = Person.GetActorLocation() + Person.GetAnim()->GetSway();
	double Turned = 0.0;
	// The leaf starts in this very frame once the hand has had its time.
	const bool bMoves = Door->GetDoorModel().IsMoving() || Errand.DoorSec >= Errand.ReachSec - UE_KINDA_SMALL_NUMBER;
	const FVector Palm = Door->PalmOnLeaf(Person.GetActorLocation(), Errand.bLeftHand, Errand.HandUpCm,
	                                      bMoves ? DeltaSeconds : 0.0, Turned);
	const FVector Away = Door->LeafNormal(Person.GetActorLocation(), Errand.bLeftHand, Turned);
	if (!bMoves && Errand.DoorSec > 0.3 * Errand.ReachSec)
	{
		LeanIn(Person, Errand, Palm, -Away);
	}
	if (bMoves && !Errand.SwayCm.IsZero())
	{
		Person.GetAnim()->SetSway(FVector::ZeroVector, DoorBackSec);
		Errand.SwayCm = FVector::ZeroVector;
	}
	const FVector Shoulder = Feet + FVector(0.0, 0.0, Errand.HandUpCm + ShoulderOverHandCm) +
	                         Person.GetActorRightVector() * (Errand.bLeftHand ? -18.0 : 18.0);
	const bool bHolds = Turned < LetGoTurned && Errand.DoorSec < Errand.ReachSec + 1.2 &&
	                    (Errand.DoorSec < Errand.ReachSec || FVector::Dist(Palm, Shoulder) < MostReachCm);
	Errand.HandWeight = bHolds ? FMath::Min(1.0, Errand.HandWeight + DeltaSeconds / FMath::Max(0.05, Errand.ReachSec))
	                           : Errand.HandWeight - DeltaSeconds / HandFadeSec;
	FMurimResidentReach Reach;
	Reach.bLeft = Errand.bLeftHand;
	if (Errand.HandWeight <= 0.0)
	{
		Errand.HandWeight = 0.0;
		Errand.Door.Reset();
		Person.GetAnim()->SetSway(FVector::ZeroVector, DoorBackSec);
		Person.GetAnim()->SetStepSeconds(UsualStepSec);
	}
	Reach.Weight = FMath::SmoothStep(0.0, 1.0, Errand.HandWeight);
	Reach.Normal = Person.GetMesh()->GetComponentTransform().InverseTransformVectorNoScale(Away);
	Reach.PalmCm = Person.GetMesh()->GetComponentTransform().InverseTransformPosition(Palm);
	Person.GetAnim()->SetReach(Reach);
}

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
		const double Lift = Errand.Seat->TopCm - (IsInBed(Move) ? BedTopCm : SeatTopCm);
		Errand.SeatLiftCm =
		    Errand.bOnSeat ? FMath::FInterpConstantTo(Errand.SeatLiftCm, Lift, DeltaSeconds, 5.0) : Lift;
		if (!Errand.bOnSeat)
		{
			Person.SetSeatTop(Errand.Seat->MiddleCm, Errand.Seat->HalfCm, Errand.Seat->YawDeg);
		}
		Errand.bOnSeat = true;
		Person.GetAnim()->SetSeatLift(Errand.SeatLiftCm);
		const bool bLies = Posture == EMurimResidentPosture::Lying && !Person.GetMoveFacts().bDoze;
		Person.SetBodyHeight(bLies                                        ? Errand.Seat->TopCm + 0.5 * LyingBodyCm
		                     : Posture != EMurimResidentPosture::Standing ? SeatedBodyCm
		                                                                  : 0.0);
		return;
	}
	Person.SetSeatTop(FVector::ZeroVector, FVector2D::ZeroVector, 0.0);
	Person.SetBodyHeight(0.0);
	Person.GetAnim()->SetSeatLift(0.0);
	// Clear of the seat again, or no route could begin here.
	Errand.bOnSeat = false;
	Errand.GoCm = Errand.Seat->CameFromCm;
	Errand.Seat.Reset();
}

void UMurimResidentMoveSubsystem::StepPerson(AMurimResidentActor& Person, FErrand& Errand, double DeltaSeconds) const
{
	using namespace MurimResidentErrandSteps;
	const bool bHadErrand = Errand.GoCm.IsSet() || Errand.FaceYawDeg.IsSet();
	const bool bThere = StepWay(Person, Errand, DeltaSeconds);
	const bool bTurned = StepTurn(Person, Errand, DeltaSeconds);
	if (bHadErrand && bThere && bTurned)
	{
		Person.GetAnim()->SetWayAhead(0.0, 0.0);
		Person.ReadShelter(GetWorld()->GetSubsystem<UMurimTimeWeatherSubsystem>());
		Errand.SettleSec = 0.0;
	}
	Errand.SettleSec += DeltaSeconds;
	// Nobody sees the feet of somebody who is not drawn, and those do not step either.
	const bool bSettled = Person.GetAnim()->GetPlayer().GetSteps().IsSettled() || Errand.SettleSec > MostSettleSec;
	if (bThere && bTurned && Errand.Then.IsSet() && bSettled)
	{
		const EMurimResidentMove Then = Errand.Then.GetValue();
		Errand.Then.Reset();
		if (!Person.Do(Then))
		{
			Errand.Seat.Reset();
		}
	}
	StepSway(Person, Errand, DeltaSeconds);
	StepHand(Person, Errand, DeltaSeconds);
	StepSeat(Person, Errand, DeltaSeconds);
}
