#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Core/MurimConstants.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "Residents/MurimResidentSubsystem.h"

/** murim.Residents.Do and murim.Residents.Feet. For captures and tests, never in Shipping. */
namespace MurimResidentMoveDev
{
struct FOrder
{
	UMurimResidentMoveSubsystem& Bodies;
	AMurimResidentActor& Person;
	TArray<FString> Words; // After the name of the move

	/** Absent words take the usual value. False when a word is no number or out of range. */
	bool Number(int32 Index, double Usual, double Least, double Most, double& Out) const
	{
		Out = Usual;
		return !Words.IsValidIndex(Index) ||
		       (LexTryParseString(Out, *Words[Index]) && FMath::IsFinite(Out) && Out >= Least && Out <= Most);
	}
	bool Side(EMurimResidentSide& Out) const
	{
		static const TPair<const TCHAR*, EMurimResidentSide> Sides[] = {{TEXT("front"), EMurimResidentSide::Front},
		                                                                {TEXT("back"), EMurimResidentSide::Back},
		                                                                {TEXT("left"), EMurimResidentSide::Left},
		                                                                {TEXT("right"), EMurimResidentSide::Right}};
		for (const auto& Known : Sides)
		{
			if (Words.Num() == 1 && Words[0].Equals(Known.Key, ESearchCase::CaseSensitive))
			{
				Out = Known.Value;
				return true;
			}
		}
		return false;
	}
};

using FHandler = bool (*)(const FOrder&);

bool SitOrLie(const FOrder& Order, bool bBed)
{
	// Without a place they settle where they stand, as if the seat were right behind them.
	double Top = 0.0;
	double X = 0.0;
	double Y = 0.0;
	double Yaw = 0.0;
	const FVector Here = Order.Person.GetActorLocation();
	const double Facing = Order.Person.GetActorRotation().Yaw;
	const FMurimResidentMoves& Facts = Order.Person.GetMoveFacts();
	const double Back = bBed ? Facts.FeetCm[0] + Facts.BedAheadCm : Facts.FeetCm[0] - Facts.SeatBackCm;
	const double Right = Facts.FeetCm[1] + (bBed ? Facts.BedRightCm : 0.0);
	const FVector Behind = Here + FRotator(0.0, Facing, 0.0).RotateVector(FVector(Back, Right, 0.0));
	const bool bRead = Order.Number(0, bBed ? 47.5 : 47.0, 5.0, 60.0, Top) &&
	                   Order.Number(1, Behind.X, -60000.0, 60000.0, X) &&
	                   Order.Number(2, Behind.Y, -60000.0, 60000.0, Y) && Order.Number(3, Facing, -360.0, 360.0, Yaw);
	const int32 Count = Order.Words.Num();
	if (!bRead || (Count != 0 && Count != 1 && Count != 4))
	{
		return false;
	}
	const FTransform Place(FRotator(0.0, Yaw, 0.0), FVector(X, Y, Here.Z));
	return bBed ? Order.Bodies.LieAt(&Order.Person, Place, Top) : Order.Bodies.SitAt(&Order.Person, Place, Top);
}

bool Turn(const FOrder& Order)
{
	double Yaw = 0.0;
	return Order.Words.Num() == 1 && Order.Number(0, 0.0, -360.0, 360.0, Yaw) &&
	       Order.Bodies.FaceYaw(&Order.Person, Yaw);
}

bool Point(const FOrder& Order)
{
	double X = 0.0;
	double Y = 0.0;
	const FVector Ahead = Order.Person.GetActorLocation() + Order.Person.GetActorForwardVector() * 300.0;
	return (Order.Words.IsEmpty() || Order.Words.Num() == 2) && Order.Number(0, Ahead.X, -60000.0, 60000.0, X) &&
	       Order.Number(1, Ahead.Y, -60000.0, 60000.0, Y) &&
	       Order.Bodies.GestureOut(&Order.Person, FVector(X, Y, Ahead.Z));
}

bool Gait(const FOrder& Order)
{
	EMurimResidentMove Move = EMurimResidentMove::Walk;
	return Order.Words.Num() == 1 && MurimResidentMoves::Parse(Order.Words[0], Move) &&
	       Order.Bodies.SetGait(&Order.Person, Move);
}

template <bool (UMurimResidentMoveSubsystem::*Method)(AMurimResidentActor*)> bool Plain(const FOrder& Order)
{
	return Order.Words.IsEmpty() && (Order.Bodies.*Method)(&Order.Person);
}

const TPair<const TCHAR*, FHandler> Handlers[] = {
    {TEXT("Gait"), &Gait},
    {TEXT("Turn"), &Turn},
    {TEXT("StepAside"),
     [](const FOrder& O)
     {
	     EMurimResidentSide S = EMurimResidentSide::Front;
	     return O.Side(S) && O.Bodies.StepAside(&O.Person, S);
     }},
    {TEXT("Stumble"),
     [](const FOrder& O)
     {
	     EMurimResidentSide S = EMurimResidentSide::Front;
	     return O.Side(S) && O.Bodies.Stumble(&O.Person, S);
     }},
    {TEXT("Sit"), [](const FOrder& O) { return SitOrLie(O, false); }},
    {TEXT("Sleep"), [](const FOrder& O) { return SitOrLie(O, true); }},
    {TEXT("GestureOut"), &Point},
    {TEXT("Eat"), &Plain<&UMurimResidentMoveSubsystem::Eat>},
    {TEXT("GetUp"), &Plain<&UMurimResidentMoveSubsystem::GetUp>},
    {TEXT("Work"), &Plain<&UMurimResidentMoveSubsystem::Work>},
    {TEXT("Sweep"), &Plain<&UMurimResidentMoveSubsystem::Sweep>},
    {TEXT("PickUp"), &Plain<&UMurimResidentMoveSubsystem::PickUp>},
    {TEXT("PutDown"), &Plain<&UMurimResidentMoveSubsystem::PutDown>},
    {TEXT("TakeOff"), &Plain<&UMurimResidentMoveSubsystem::TakeOff>},
    {TEXT("PutOn"), &Plain<&UMurimResidentMoveSubsystem::PutOn>},
    {TEXT("Salute"), &Plain<&UMurimResidentMoveSubsystem::Salute>},
    {TEXT("Rest"), &Plain<&UMurimResidentMoveSubsystem::Rest>},
};

AMurimResidentActor* FindPerson(const TArray<FString>& Args, const UWorld* World)
{
	int32 Id = 0;
	const auto* Cast = World ? World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	return Cast && !Args.IsEmpty() && LexTryParseString(Id, *Args[0]) ? Cast->FindResident(Id) : nullptr;
}

void Do(const TArray<FString>& Args, UWorld* World)
{
	AMurimResidentActor* Person = FindPerson(Args, World);
	auto* Bodies = World ? World->GetSubsystem<UMurimResidentMoveSubsystem>() : nullptr;
	if (Person && Bodies && Args.Num() >= 2 && Args.Num() <= 6)
	{
		FOrder Order{*Bodies, *Person, {}};
		Order.Words.Append(Args.GetData() + 2, Args.Num() - 2);
		for (const auto& Known : Handlers)
		{
			if (Args[1].Equals(Known.Key, ESearchCase::CaseSensitive) && Known.Value(Order))
			{
				return;
			}
		}
	}
	UE_LOG(LogMurimGame, Warning,
	       TEXT("Move refused. Use murim.Residents.Do <id> Gait <Walk|Loaded|Frail|Snow>, Turn <yaw>, StepAside or "
	            "Stumble <front|back|left|right>, Sit or Sleep [top [x y yaw]], GestureOut [x y], or Eat, GetUp, Work, "
	            "Sweep, PickUp, PutDown, TakeOff, PutOn, Salute, Rest"));
}

/** One line for each foot, for captures and bug reports. */
void DescribeFeet(const TArray<FString>& Args, UWorld* World)
{
	const AMurimResidentActor* Person = FindPerson(Args, World);
	const UMurimResidentAnimInstance* Anim = Person ? Person->GetAnim() : nullptr;
	if (!Anim)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Use murim.Residents.Feet <id>"));
		return;
	}
	const FMurimResidentPlayer& Player = Anim->GetPlayer();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimResidentFootPose& Foot = Player.GetSteps().GetFoot(Side);
		UE_LOG(LogMurimGame, Display, TEXT("%s %s %s %s at %s yaw %.1f lift %.2f pitch %.1f"),
		       *FMurimResidentsConfig::NameOf(Person->GetResident().Id), MurimResidentMoves::NameOf(Player.GetMove()),
		       Side == 0 ? TEXT("left") : TEXT("right"), Foot.bPlanted ? TEXT("stands") : TEXT("swings"),
		       *Foot.Print.PlaceCm.ToString(), Foot.Print.YawDeg, Foot.LiftCm, Foot.PitchDeg);
	}
}

const FAutoConsoleCommandWithWorldAndArgs
    DoCommand(TEXT("murim.Residents.Do"), TEXT("Everyday movements. Example: murim.Residents.Do 1 StepAside left"),
              FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Do), ECVF_Cheat);
const FAutoConsoleCommandWithWorldAndArgs
    FeetCommand(TEXT("murim.Residents.Feet"),
                TEXT("Where the soles of a resident stand. Example: murim.Residents.Feet 1"),
                FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&DescribeFeet), ECVF_Cheat);
} // namespace MurimResidentMoveDev

#endif
