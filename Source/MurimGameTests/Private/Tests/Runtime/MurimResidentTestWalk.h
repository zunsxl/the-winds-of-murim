#pragma once

#include "Core/MurimGameMode.h"
#include "Hero/MurimHeroCharacter.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimFooting.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentNavigationSubsystem.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimResidentTestCity.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace MurimResidentTravel
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FCityWalk : MurimResidentRuntime::FCity
{
	AMurimGameMode* Mode = nullptr;
	UMurimResidentSubsystem* Cast = nullptr;
	UMurimDoorRegistrySubsystem* Doors = nullptr;
	UMurimResidentNavigationSubsystem* Travel = nullptr;
	const FMurimFootpaths* Routes = nullptr;
	AMurimResidentActor* Person = nullptr;
	double Metres = 0.0;

	bool Start()
	{
		if (!Load())
		{
			return false;
		}
		Mode = World->GetAuthGameMode<AMurimGameMode>();
		Cast = World->GetSubsystem<UMurimResidentSubsystem>();
		Doors = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
		Travel = World->GetSubsystem<UMurimResidentNavigationSubsystem>();
		if (!Mode || !Cast || !Doors || !Travel)
		{
			return false;
		}
		Cast->SummonCast();
		Cast->FinishCast();
		Mode->StartNewSession();
		Cast->Tick(0.2f);
		Person = Cast->FindResident(1);
		Routes = Travel->GetFootpaths();
		return Routes && Person && Cast->CountResidents() == 24 && Doors->GetDoorCount() == 302;
	}

	void Step(float Delta)
	{
		const bool bPaused = Mode->GetSessionState() != EMurimGameSessionState::LiveCity;
		if (const AMurimHeroCharacter* Hero = Mode->GetHero())
		{
			Doors->StepAllDoors(Delta, bPaused, Hero->GetDoorBody());
		}
		else
		{
			Doors->StepAllDoors(Delta, bPaused);
		}
		Travel->Tick(Delta);
	}

	FVector Target(const FString& Name) const
	{
		const int32* Id = Routes->GetPlaces().Find(Name);
		return Id ? Routes->GetPoints()[*Id] : FVector::ZeroVector;
	}

	bool Arrive(FAutomationTestBase& Test, const FVector& Goal, int32 Link = INDEX_NONE, float Delta = 0.25f,
	            double BudgetSec = 0.0, AMurimDoorActor* ViaDoor = nullptr)
	{
		const FVector Start = Person->GetActorLocation();
		const double Length = FVector::Dist2D(Start, Goal);
		// A single leg may include turning, door time and the slowest walk in the cast.
		const int32 Limit = FMath::CeilToInt((BudgetSec > 0 ? BudgetSec : 8.0 + Length / 40.0) / Delta);
		double StandingSec = 0.0;
		bool bOpened = false;
		const auto Fail = [&](const TCHAR* Why)
		{
			Test.AddError(FString::Printf(TEXT("%s on link %d, %s to %s, at %s, state %d"), Why, Link,
			                              *Start.ToString(), *Goal.ToString(), *Person->GetActorLocation().ToString(),
			                              int32(Travel->GetState(Person))));
			return false;
		};
		const FString DoorId = Link != INDEX_NONE ? Routes->GetLinks()[Link].DoorId : FString();
		AMurimDoorActor* Door = DoorId.IsEmpty() ? nullptr : Doors->FindDoorById(DoorId);
		if (!DoorId.IsEmpty() && !Door)
		{
			return Fail(TEXT("Unregistered door"));
		}
		for (int32 Frame = 0; Frame < Limit; ++Frame)
		{
			const FVector Was = Person->GetActorLocation();
			Step(Delta);
			bOpened |= ViaDoor && ViaDoor->GetDoorModel().IsFullyOpen();
			const FVector Now = Person->GetActorLocation();
			const double Moved = FVector::Dist2D(Was, Now);
			Metres += Moved * .01;
			StandingSec = Moved < .001 ? StandingSec + Delta : 0.0;
			if (StandingSec > 6.0)
			{
				return Fail(TEXT("No progress"));
			}
			if (Moved > 140.0 * Delta + 0.01 || FMath::Abs(Now.Z - Was.Z) > 2 * FMurimFooting::StepCm + 0.5)
			{
				return Fail(TEXT("Skipped a step"));
			}
			if (Door && Moved > 0.01 && Door->GetDoorModel().GetOpenAmount01() < 0.999)
			{
				return Fail(TEXT("Moved before the leaves cleared"));
			}
			if (Link != INDEX_NONE &&
			    FMath::PointDistToSegmentSquared(FVector(Now.X, Now.Y, 0), FVector(Start.X, Start.Y, 0),
			                                     FVector(Goal.X, Goal.Y, 0)) > 0.25)
			{
				return Fail(TEXT("Took a different link"));
			}
			if (Travel->GetState(Person) == EMurimWalkState::Arrived)
			{
				if (ViaDoor && !bOpened)
				{
					return Fail(TEXT("Missed the expected doorway"));
				}
				for (int32 I = 0; Door && !Door->GetDoorModel().IsFullyClosed() && I < 20; ++I)
				{
					Step(0.2f);
				}
				if (Door && !Door->GetDoorModel().IsFullyClosed())
				{
					return Fail(TEXT("Door stayed open"));
				}
				return (FVector::Dist2D(Now, Goal) <= 0.1 && FMath::Abs(Now.Z - Goal.Z) <= 3.0) ||
				       Fail(TEXT("Wrong destination or storey"));
			}
			if (Travel->GetState(Person) == EMurimWalkState::Blocked)
			{
				return Fail(TEXT("Blocked"));
			}
		}
		return Fail(TEXT("Over deadline"));
	}

	bool Go(FAutomationTestBase& Test, const FString& Name, float Delta = .05f)
	{
		return Test.TestTrue(*FString::Printf(TEXT("Start walk to %s"), *Name), Travel->WalkToPlace(Person, Name)) &&
		       Arrive(Test, Target(Name), INDEX_NONE, Delta, 1800.0);
	}
};
} // namespace MurimResidentTravel
