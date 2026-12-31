#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Residents/MurimResidentMaterial.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentGaitsTest, "MurimGame.Runtime.Residents.T_ENG_78_Gaits",
                                 MurimResidentFeet::Flags)
bool FMurimResidentGaitsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	{
		// The measure itself: a drawn body that is pushed half a centimetre has to show as a slide of just that.
		AMurimResidentActor* First = Stage.Cast->FindResident(1);
		FFeetWatch Pushed(*First);
		FStage::Pose(*First, Pushed, 1.0 / 60.0);
		First->SetActorLocation(First->GetActorLocation() + FVector(0.3, 0.4, 0.0));
		Pushed.Sample(1.0 / 60.0);
		TestTrue(FString::Printf(TEXT("T-ENG-78 the measure sees a slide of %.4f cm"), Pushed.SlideCm),
		         FMath::IsNearlyEqual(Pushed.SlideCm, 0.5, 0.01));
		FStage::Pose(*First, Pushed, 1.0 / 60.0);
	}
	double Worst = 0.0;
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		for (const EMurimResidentMove Gait : {EMurimResidentMove::Walk, EMurimResidentMove::Loaded,
		                                      EMurimResidentMove::Frail, EMurimResidentMove::Snow})
		{
			if (!Person->CanDo(Gait))
			{
				continue; // T-ENG-83 lists what is missing
			}
			for (const double Turn : {0.0, 45.0, -45.0})
			{
				Stage.Stand(*Person);
				Person->SetGait(Gait);
				FFeetWatch Watch(*Person);
				const double Dt = Turn == 0.0 ? 1.0 / 60.0 : 1.0 / 30.0;
				// Whoever carries the bundle sets their own things down and picks it up before the first step.
				double Waited = 0.0;
				for (; Waited < 15.0 && !Person->GetReadyToWalk(); Waited += Dt)
				{
					Stage.Run(*Person, Watch, Dt, Dt);
				}
				TestTrue(FString::Printf(TEXT("T-ENG-78 %d is ready for %s after %.1f s"), Person->GetResident().Id,
				                         MurimResidentMoves::NameOf(Gait), Waited),
				         Waited < 15.0);
				const EMurimResidentMove Played = Stage.March(*Person, Watch, Turn == 0.0 ? 350.0 : 260.0, Turn, Dt);
				TestEqual(
				    FString::Printf(TEXT("T-ENG-78 %d walks in the gait that was asked for"), Person->GetResident().Id),
				    FString(MurimResidentMoves::NameOf(Played)), FString(MurimResidentMoves::NameOf(Gait)));
				const FMurimResidentClipSpec* Clip = Person->GetMoveFacts().Find(Gait);
				if (Gait == EMurimResidentMove::Loaded && !TestNotNull(TEXT("T-ENG-78 facts of the loaded walk"), Clip))
				{
					continue;
				}
				TestEqual(TEXT("T-ENG-78 the bundle is in the arms of those who carry it"),
				          Person->GetMoves().HoldsBundle(), Gait == EMurimResidentMove::Loaded && Clip->bAside);
				const TArray<float>& Slots = Person->GetMesh()->GetCustomPrimitiveData().Data;
				TestEqual(TEXT("T-ENG-78 only the delivered walk is drawn as it was delivered"),
				          Slots.IsValidIndex(MurimResidentMaterial::SlimSlot) ? Slots[MurimResidentMaterial::SlimSlot]
				                                                              : 0.0f,
				          Gait == EMurimResidentMove::Walk ? 0.0f : 1.0f);
				Stage.Run(*Person, Watch, 1.2, Dt);
				Watch.Check(*this, FString::Printf(TEXT("T-ENG-78 %s turning at %.0f"),
				                                   MurimResidentMoves::NameOf(Gait), Turn));
				TestTrue(FString::Printf(TEXT("T-ENG-78 enough steps to judge, %d"), Watch.Plants), Watch.Plants >= 6);
				TestTrue(FString::Printf(TEXT("T-ENG-78 both feet of %d settle after %s at %.0f, %d steps"),
				                         Person->GetResident().Id, MurimResidentMoves::NameOf(Gait), Turn,
				                         Person->GetAnim()->GetPlayer().GetSteps().CountSteps()),
				         Person->GetAnim()->GetPlayer().GetSteps().IsSettled());
				Worst = FMath::Max(Worst, Watch.SlideCm);
			}
		}
	}
	// With load and tools left behind. The clip that plays has to be the one for free hands.
	int32 OwnClips = 0;
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		for (const EMurimResidentMove Gait : {EMurimResidentMove::Frail, EMurimResidentMove::Snow})
		{
			constexpr double Dt = 1.0 / 30.0;
			Stage.Stand(*Person);
			FFeetWatch Watch(*Person);
			TestTrue(TEXT("T-ENG-78 sets load and tools down"), Stage.Bodies->TakeOff(Person));
			for (double Now = 0.0; Now < 15.0 && Person->GetMoves().IsBusy(); Now += Dt)
			{
				Stage.Run(*Person, Watch, Dt, Dt);
			}
			Person->SetLeavesThings(true);
			Person->SetGait(Gait);
			TestTrue(TEXT("T-ENG-78 and is ready at once"), Person->GetReadyToWalk());
			const EMurimResidentMove Own =
			    Gait == EMurimResidentMove::Frail ? EMurimResidentMove::FrailBare : EMurimResidentMove::SnowBare;
			const bool bOwn = Person->CanDo(Own);
			const double Pace = Person->GetPaceCmPerSec(false);
			TestTrue(FString::Printf(TEXT("T-ENG-78 %d goes %.0f cm a second"), Person->GetResident().Id, Pace),
			         Pace > 20.0 && Pace <= MurimResidentMoves::PaceCmPerSec(Gait, false));
			const EMurimResidentMove Played = Stage.March(*Person, Watch, 200.0, 0.0, Dt);
			TestEqual(FString::Printf(TEXT("T-ENG-78 %d has free hands in %s"), Person->GetResident().Id,
			                          MurimResidentMoves::NameOf(Gait)),
			          FString(MurimResidentMoves::NameOf(Played)),
			          FString(MurimResidentMoves::NameOf(bOwn ? Own : EMurimResidentMove::WalkBare)));
			Stage.Run(*Person, Watch, 1.2, Dt);
			Watch.Check(*this, FString::Printf(TEXT("T-ENG-78 %s with free hands"), MurimResidentMoves::NameOf(Gait)),
			            12.0); // Setting things down is a clip like those of T-ENG-83
			Worst = FMath::Max(Worst, Watch.SlideCm);
			OwnClips += bOwn ? 1 : 0;
		}
	}
	TestEqual(TEXT("T-ENG-78 walks with free hands that have a clip of their own"), OwnClips, 48);
	AddInfo(FString::Printf(TEXT("T-ENG-78 worst slide of any planted sole in any gait %.4f cm"), Worst));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentTurnsTest, "MurimGame.Runtime.Residents.T_ENG_79_Turns",
                                 MurimResidentFeet::Flags)
bool FMurimResidentTurnsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	double Worst = 0.0;
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		Stage.Stand(*Person);
		for (const double Angle : {15.0, -45.0, 90.0, -135.0, 179.0})
		{
			for (const double Dt : {1.0 / 60.0, 1.0 / 25.0})
			{
				FFeetWatch Watch(*Person);
				const double Goal = Person->GetActorRotation().Yaw + Angle;
				TestTrue(TEXT("T-ENG-79 turn accepted"), Stage.Bodies->FaceYaw(Person, Goal));
				Stage.Run(*Person, Watch, 3.2, Dt);
				Watch.Check(*this, FString::Printf(TEXT("T-ENG-79 turn by %.0f"), Angle));
				TestTrue(TEXT("T-ENG-79 faces the new way in the stance"),
				         FMath::Abs(FMath::FindDeltaAngleDegrees(Person->GetActorRotation().Yaw, Goal)) < 0.05 &&
				             Person->GetAnim()->IsStanding() && Watch.NoFoot == 0);
				Worst = FMath::Max(Worst, Watch.SlideCm);
			}
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-79 worst slide in a turn on the spot %.4f cm"), Worst));
	return !HasAnyErrors();
}

#endif
