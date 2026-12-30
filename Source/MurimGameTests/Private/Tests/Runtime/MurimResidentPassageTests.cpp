#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Tests/Runtime/MurimResidentTestWalk.h"
#include "Core/MurimTimeWeatherSubsystem.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentDoorsInSequence, "MurimGame.Runtime.Residents.T_ENG_75_PastTheDoor",
                                 MurimResidentTravel::Flags)
bool FMurimResidentDoorsInSequence::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the city"), City.Start()))
	{
		return false;
	}

	// Walk through and turn immediately without the pause between individual requests in T-ENG-70.
	// The strong room has a turn of over 90 degrees right into the closing leaf.
	auto Through = [&](const FString& Name, int32 From, int32 To)
	{
		AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
		const auto& Points = City.Routes->GetPoints();
		City.Person->SetActorLocation(Points[From]);
		if (!TestNotNull(TEXT("Closing door"), Door) ||
		    !TestTrue(TEXT("Request a continuous walk"), City.Travel->WalkTo(City.Person, Points[To])) ||
		    !City.Arrive(*this, Points[To], INDEX_NONE, .25f, 40.0, Door))
		{
			return false;
		}
		for (int32 I = 0; I < 20 && Door->NeedsStep(); ++I)
		{
			City.Step(.25f);
		}
		if (!Door->GetDoorModel().IsFullyClosed() || !Door->AreLeavesBlockingPawns())
		{
			AddError(FString::Printf(TEXT("%s stayed open or non-solid after walking from %d to %d"), *Name, From, To));
			return false;
		}
		return true;
	};
	const auto& Places = City.Routes->GetPlaces();
	if (!Through(TEXT("D3-01_InteriorDoor_02"), Places.FindChecked(TEXT("D3-01_InteriorDoor_02/out")),
	             Places.FindChecked(TEXT("D3-01_Strong"))))
	{
		return false;
	}

	int32 Turns = 0;
	for (const auto& Door : City.Routes->GetLinks())
	{
		if (Door.DoorId.IsEmpty())
		{
			continue;
		}
		for (const int32 Exit : {Door.A, Door.B})
		{
			for (const int32 Id : City.Routes->LinksAt(Exit))
			{
				const auto& Next = City.Routes->GetLinks()[Id];
				if (Next.DoorId.IsEmpty())
				{
					if (!Through(Door.DoorId, Door.Other(Exit), Next.Other(Exit)))
					{
						return false;
					}
					++Turns;
				}
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-75 checked %d turns after doorways"), Turns));
	return TestTrue(TEXT("At least two follow-on walks per door on average"), Turns >= 604);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentSailLoft, "MurimGame.Runtime.Residents.T_ENG_75_SailLoft",
                                 MurimResidentTravel::Flags)
bool FMurimResidentSailLoft::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the furnished city"), City.Start()) || !City.Go(*this, TEXT("D1-01_Loft")))
	{
		return false;
	}
	// This spot under the separately placed SM_Sail_Hung has a solid floor and no pawn collision.
	const FVector Sail(-15752, -3160, 651.3);
	const FMurimFooting Ground(*City.World, City.Person);
	TestTrue(TEXT("No physics hull at the sail"), Ground.CanStand(Sail));
	const FMurimFooting Live(*City.Person, *City.Routes);
	const FVector Near = Sail - FVector(0, 4, 0);
	TestTrue(TEXT("Only the cloth blocks this step"), Ground.Measure(Near, Sail));
	TestFalse(TEXT("The measured walk also respects the sail"), Live.Measure(Near, Sail));
	TestFalse(TEXT("Do not join through cloth"),
	          City.Routes->AllowsWalk(Sail - FVector(0, 75, 0), Sail + FVector(0, 75, 0)));
	TestFalse(TEXT("No free-position order into the sail"), City.Travel->WalkTo(City.Person, Sail));
	TestFalse(TEXT("No free-position order into the net"),
	          City.Travel->WalkTo(City.Person, FVector(-16050, -2640, 651.3)));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentParkedHero, "MurimGame.Runtime.Residents.T_ENG_75_ParkedHero",
                                 MurimResidentTravel::Flags)
bool FMurimResidentParkedHero::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-75 load the city with the hero"), City.Start() && City.Mode->IsHeroActive()))
	{
		return false;
	}
	const FString Near = TEXT("ST-00a/cross1/a");
	const FString Far = TEXT("ST-00a/cross1/b");
	AMurimHeroCharacter* Hero = City.Mode->GetHero();
	if (!City.Go(*this, Near))
	{
		return false;
	}
	const FVector A = City.Target(Near);
	const FVector B = City.Target(Far);
	Hero->PlaceAt(B, 0);
	City.Mode->TogglePlayMode();
	TestFalse(TEXT("The inspection camera parks the hero"), Hero->GetActorEnableCollision());
	const FMurimFooting Ground(*City.World, City.Person);
	TestFalse(TEXT("The parked hero keeps her space"), City.Travel->WalkTo(City.Person, B));
	TestFalse(TEXT("A parked hero occupies the destination"), Ground.CanStand(B));
	TestTrue(TEXT("A resident can request the named place"), City.Travel->WalkToPlace(City.Person, Far));
	for (int32 I = 0; I < 30; ++I)
	{
		City.Step(.05f);
	}
	const FMurimDoorBody Body = Hero->GetDoorBody();
	TestTrue(TEXT("Waits outside her capsule while she is parked"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Body.FeetCm) >=
	                 Body.RadiusCm + FMurimFooting::RadiusCm);
	City.Mode->TogglePlayMode();
	TestTrue(TEXT("Returning to the hero leaves both people clear"),
	         Hero->GetActorEnableCollision() && City.Person->GetActorLocation().Equals(A, .1));
	City.Mode->ReturnHeroToStart();
	if (!City.Arrive(*this, B))
	{
		return false;
	}
	// Park her in the way after the first step, once the resident has cached the floor profile.
	if (!TestTrue(TEXT("Begin a clear crossing"), City.Travel->WalkToPlace(City.Person, Near)))
	{
		return false;
	}
	for (int32 I = 0; I < 30 && City.Person->GetActorLocation().Equals(B, .1); ++I)
	{
		City.Step(.05f);
	}
	Hero->PlaceAt((A + B) * .5, 0);
	City.Mode->TogglePlayMode();
	for (int32 I = 0; I < 25; ++I)
	{
		City.Step(.05f);
	}
	TestTrue(TEXT("A parked hero also stops an underway walk"),
	         City.Travel->GetState(City.Person) == EMurimWalkState::Waiting &&
	             FVector::Dist2D(City.Person->GetActorLocation(), Hero->GetFeetCm()) >=
	                 Body.RadiusCm + FMurimFooting::RadiusCm);
	City.Mode->TogglePlayMode();
	City.Mode->ReturnHeroToStart();
	return City.Arrive(*this, A) && !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentWaitingOrders, "MurimGame.Runtime.Residents.T_ENG_76_WaitingOrders",
                                 MurimResidentTravel::Flags)
bool FMurimResidentWaitingOrders::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load the saved city"), City.Start()))
	{
		return false;
	}
	const FString Name = TEXT("D1-01_Door_01");
	AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
	if (!TestNotNull(TEXT("Gate"), Door) || !City.Go(*this, Name + TEXT("/out")))
	{
		return false;
	}
	const FVector Start = City.Person->GetActorLocation();
	for (const bool bCancel : {true, false})
	{
		if (!TestTrue(TEXT("Go inside"), City.Travel->WalkToPlace(City.Person, Name + TEXT("/in"))))
		{
			return false;
		}
		for (int32 I = 0; I < 40 && Door->GetDoorModel().GetOpenAmount01() == 0.0; ++I)
		{
			City.Step(.05f);
		}
		TestTrue(TEXT("Still outside while the door opens"),
		         Door->GetDoorModel().IsMoving() && City.Person->GetActorLocation().Equals(Start, .1));
		if (bCancel)
		{
			City.Travel->Stop(City.Person);
			TestTrue(TEXT("An unstarted crossing can be cancelled immediately"),
			         City.Travel->GetState(City.Person) == EMurimWalkState::Idle);
		}
		else
		{
			TestTrue(TEXT("Change destination while outside"),
			         City.Travel->WalkToPlace(City.Person, Name + TEXT("/out")));
			TestTrue(TEXT("The replacement order starts on the near side"),
			         City.Travel->GetState(City.Person) == EMurimWalkState::Arrived);
		}
		for (int32 I = 0; I < 80; ++I)
		{
			City.Step(.05f);
			if (!City.Person->GetActorLocation().Equals(Start, .1))
			{
				AddError(TEXT("Entered the gate after cancellation or redirection"));
				return false;
			}
		}
		TestTrue(TEXT("The abandoned request let the gate close"), Door->GetDoorModel().IsFullyClosed());
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentOppositeDoors, "MurimGame.Runtime.Residents.T_ENG_76_OppositeDoors",
                                 MurimResidentTravel::Flags)
bool FMurimResidentOppositeDoors::RunTest(const FString&)
{
	using namespace MurimResidentTravel;
	FCityWalk City;
	if (!TestTrue(TEXT("T-ENG-76 load two walkers"), City.Start()))
	{
		return false;
	}
	AMurimResidentActor* One = City.Person;
	AMurimResidentActor* Two = City.Cast->FindResident(2);
	if (!TestNotNull(TEXT("Companion"), Two))
	{
		return false;
	}
	int32 Tested = 0;
	for (const bool bSnow : {false, true})
	{
		if (bSnow)
		{
			auto* Weather = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			Weather->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
			Weather->ForceWeather(EMurimWeatherState::Snow, true);
			if (!TestTrue(TEXT("Start in winter snow"), Weather->GetDisplayWeather() == EMurimWeatherState::Snow))
			{
				return false;
			}
			Swap(One, Two);
		}
		const float Step = bSnow ? .25f : .05f;
		const auto MaxStep = [=](const AMurimResidentActor& Walker)
		{ return FMath::Min(140., Walker.GetWalkCycleCm() * 1.2) * (bSnow ? .75 : 1.) * Step + .01; };
		const double FirstLimit = MaxStep(*One), SecondLimit = MaxStep(*Two);
		for (const auto& Link : City.Routes->GetLinks())
		{
			if (Link.DoorId.IsEmpty())
			{
				continue;
			}
			const FString& Name = Link.DoorId;
			++Tested;
			AMurimDoorActor* Door = City.Doors->FindDoorById(Name);
			const FString In = Name + TEXT("/in"), Out = Name + TEXT("/out");
			const FVector A = City.Target(In), B = City.Target(Out);
			One->SetActorLocationAndRotation(A, (B - A).Rotation());
			Two->SetActorLocationAndRotation(B, (A - B).Rotation());
			if (!TestNotNull(TEXT("Real door"), Door) ||
			    !TestTrue(TEXT("Opposing requests"),
			              City.Travel->WalkToPlace(One, Out) && City.Travel->WalkToPlace(Two, In)))
			{
				return false;
			}
			for (int32 I = 0; I * Step < 15.f; ++I)
			{
				const FVector WasOne = One->GetActorLocation(), WasTwo = Two->GetActorLocation();
				City.Step(Step);
				const FVector Here = One->GetActorLocation(), There = Two->GetActorLocation();
				if (FVector::Dist2D(Here, There) < 2.0 * FMurimFooting::RadiusCm ||
				    FVector::Dist2D(WasOne, Here) > FirstLimit || FVector::Dist2D(WasTwo, There) > SecondLimit ||
				    !City.Routes->AllowsWalk(WasOne, Here) || !City.Routes->AllowsWalk(WasTwo, There) ||
				    ((!WasOne.Equals(Here, .01) || !WasTwo.Equals(There, .01)) &&
				     Door->GetDoorModel().GetOpenAmount01() < .999))
				{
					AddError(FString::Printf(TEXT("Unsafe movement while passing at %s"), *Name));
					return false;
				}
				if (City.Travel->GetState(One) == EMurimWalkState::Arrived &&
				    City.Travel->GetState(Two) == EMurimWalkState::Arrived && Door->GetDoorModel().IsFullyClosed())
				{
					break;
				}
			}
			if (!TestTrue(*FString::Printf(TEXT("Both passed at %s without a detour. %s and %s"), *Name,
			                               *One->GetActorLocation().ToString(), *Two->GetActorLocation().ToString()),
			              City.Travel->GetState(One) == EMurimWalkState::Arrived &&
			                  City.Travel->GetState(Two) == EMurimWalkState::Arrived &&
			                  One->GetActorLocation().Equals(B, .1) && Two->GetActorLocation().Equals(A, .1) &&
			                  Door->GetDoorModel().IsFullyClosed() && Door->AreLeavesBlockingPawns()))
			{
				return false;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-76 completed %d doorway exchanges"), Tested));
	TestEqual(TEXT("All doors at both step rates"), Tested, 604);
	return !HasAnyErrors();
}

#endif
