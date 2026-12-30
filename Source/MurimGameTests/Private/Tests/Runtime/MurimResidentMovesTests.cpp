#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/Paths.h"
#include "Residents/MurimResidentMaterial.h"
#include "StaticMeshResources.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"

namespace MurimResidentFeet
{
using EMove = EMurimResidentMove;

/** Plays until the rules have arrived at Goal, and a little longer. */
bool Arrive(const FStage& Stage, AMurimResidentActor& Person, FFeetWatch& Watch, EMove Goal, double Dt = 1.0 / 30.0)
{
	double Now = 0.0;
	while (Now < 16.0 && (Person.GetMoves().GetMove() != Goal || Person.GetMoves().IsBusy()))
	{
		Stage.Run(Person, Watch, Dt, Dt);
		Now += Dt;
	}
	Stage.Run(Person, Watch, 0.6, Dt);
	return Now < 16.0;
}

double HipHeight(const FFeetWatch& Watch)
{
	return Watch.Bone(0, FMurimResidentRig::Thigh).GetLocation().Z;
}

/** The drawn points themselves. The box of the component is far larger than a thin thing that lies askew in it. */
FBox BoxOf(const UStaticMeshComponent& Piece)
{
	FBox Out(ForceInit);
	const FPositionVertexBuffer& Points =
	    Piece.GetStaticMesh()->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
	for (uint32 Index = 0; Index < Points.GetNumVertices(); ++Index)
	{
		Out += Piece.GetComponentTransform().TransformPosition(FVector(Points.VertexPosition(Index)));
	}
	return Out;
}

float Slot(const AMurimResidentActor& Person, int32 Index)
{
	const TArray<float>& Slots = Person.GetMesh()->GetCustomPrimitiveData().Data;
	return Slots.IsValidIndex(Index) ? Slots[Index] : 0.0f;
}
} // namespace MurimResidentFeet

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentClipsTest, "MurimGame.Runtime.Residents.T_ENG_83_EveryClip",
                                 MurimResidentFeet::Flags)
bool FMurimResidentClipsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	TArray<FString> Missing;
	int32 Played = 0;
	// A set of clips from before these two were made is whole without them. Once one person has them, all do.
	const auto IsNew = [](EMove Move) { return Move == EMove::FrailBare || Move == EMove::SnowBare; };
	bool bHasNew = false;
	for (const AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		bHasNew |= Person->CanDo(EMove::FrailBare) || Person->CanDo(EMove::SnowBare);
	}
	AddInfo(
	    FString::Printf(TEXT("T-ENG-83 frail and snow walk with free hands: %s"), bHasNew ? TEXT("yes") : TEXT("no")));
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		for (int32 Index = 1; Index < static_cast<int32>(EMove::Count); ++Index)
		{
			const EMove Move = static_cast<EMove>(Index);
			if (IsNew(Move) && !bHasNew)
			{
				continue;
			}
			if (!Person->CanDo(Move))
			{
				Missing.Add(FMurimResidentsConfig::NameOf(Person->GetResident().Id) + TEXT(" ") +
				            MurimResidentMoves::NameOf(Move));
				continue;
			}
			// Straight into the clip, so that each one is measured whatever may lead to it. T-ENG-86 asks properly.
			Stage.Stand(*Person);
			UMurimResidentAnimInstance* Anim = Person->GetAnim();
			if (Move == EMove::GetUp)
			{
				// Nobody gets up out of the stance.
				FFeetWatch Before(*Person);
				Anim->Play(EMove::Sleep);
				Stage.Run(*Person, Before, 0.6, 1.0 / 30.0);
			}
			FFeetWatch Watch(*Person);
			FStage::Pose(*Person, Watch, 1.0 / 30.0);
			Anim->Play(Move);
			const double Length = FMath::Min(6.0, Anim->GetLengthSec(Move)) + 0.3;
			for (double Now = 0.0; Now < Length; Now += 1.0 / 30.0)
			{
				FStage::Pose(*Person, Watch, 1.0 / 30.0);
			}
			// Whoever starts in bed has feet in the air that come from the stance in this test.
			const bool bLying = Move == EMove::LieDown || Move == EMove::Sleep || Move == EMove::GetUp;
			Watch.Check(*this, FString::Printf(TEXT("T-ENG-83 %s"), MurimResidentMoves::NameOf(Move)),
			            bLying ? 40.0 : 12.0);
			++Played;
		}
		Person->ResetMoves();
	}
	if (!Missing.IsEmpty())
	{
		const FString Text = FString::Printf(TEXT("T-ENG-83 %d clips are missing: %s"), Missing.Num(),
		                                     *FString::Join(Missing, TEXT(", ")).Left(900));
		if (bAllClipsRequired)
		{
			AddError(Text);
		}
		else
		{
			AddInfo(Text);
		}
	}
	AddInfo(FString::Printf(TEXT("T-ENG-83 played %d clips"), Played));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentPostureTest, "MurimGame.Runtime.Residents.T_ENG_83_SeatAndBed",
                                 MurimResidentFeet::Flags)
bool FMurimResidentPostureTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		if (!Person->CanDo(EMove::SitDown) || !Person->CanDo(EMove::Sleep))
		{
			continue;
		}
		const FString Who = TEXT("T-ENG-83 ") + FMurimResidentsConfig::NameOf(Person->GetResident().Id);
		Stage.Stand(*Person);
		const FVector Home = Person->GetActorLocation();
		double Seat[2] = {};
		for (const double Top : {37.0, 50.0})
		{
			FFeetWatch Watch(*Person);
			const FTransform Stool(FRotator(0.0, Person->GetActorRotation().Yaw, 0.0),
			                       Person->GetActorLocation() - Person->GetActorForwardVector() * 60.0);
			TestTrue(Who + TEXT(" sits"),
			         Stage.Bodies->SitAt(Person, Stool, Top) && Arrive(Stage, *Person, Watch, EMove::Sit));
			Seat[Top > 40.0] = HipHeight(Watch);
			TestTrue(Who + TEXT(" the trousers are drawn in and the surface knows whose"),
			         Slot(*Person, MurimResidentMaterial::SlimSlot) == 1.0f &&
			             Slot(*Person, MurimResidentMaterial::PersonSlot) == float(Person->GetResident().Id));
			TestTrue(Who + TEXT(" the cloth knows the seat"),
			         FMath::IsNearlyEqual(double(Slot(*Person, MurimResidentMaterial::SeatSlot)),
			                              Stool.GetLocation().Z + Top, 0.05));
			TestTrue(Who + TEXT(" gets up"), Stage.Bodies->GetUp(Person) && Arrive(Stage, *Person, Watch, EMove::Idle));
			Stage.Run(*Person, Watch, 1.5, 1.0 / 30.0);
			TestTrue(Who + TEXT(" is back where the seat does not touch"),
			         FVector::Dist2D(Person->GetActorLocation(), Home) < 0.5 &&
			             Slot(*Person, MurimResidentMaterial::SeatSlot) == 0.0f);
			TestTrue(Who + TEXT(" and hang as delivered in the stance"),
			         Person->GetAnim()->IsStanding() && Slot(*Person, MurimResidentMaterial::SlimSlot) == 0.0f);
			Watch.Check(*this, FString::Printf(TEXT("T-ENG-83 on a seat of %.0f cm"), Top), 12.0);
		}
		TestTrue(FString::Printf(TEXT("%s sits %.2f cm higher on the higher seat"), *Who, Seat[1] - Seat[0]),
		         FMath::IsNearlyEqual(Seat[1] - Seat[0], 13.0, 0.6));

		FFeetWatch Watch(*Person);
		const FTransform Bed(FRotator(0.0, Person->GetActorRotation().Yaw, 0.0),
		                     Person->GetActorLocation() - Person->GetActorForwardVector() * 90.0);
		TestTrue(Who + TEXT(" goes to bed"),
		         Stage.Bodies->LieAt(Person, Bed) && Arrive(Stage, *Person, Watch, EMove::Sleep));
		Stage.Run(*Person, Watch, 1.5, 1.0 / 30.0);
		TestTrue(Who + TEXT(" sleeps with shut eyes"), Person->GetAnim()->GetFace().Blink > 0.99);
		const FBox Bounds = Person->GetMesh()->Bounds.GetBox();
		TestTrue(Who + TEXT(" can be seen from head to foot"),
		         Bounds.IsInsideOrOn(Person->GetMesh()->GetBoneLocation(TEXT("head"))) &&
		             Bounds.IsInsideOrOn(Person->GetMesh()->GetBoneLocation(TEXT("ball_l"))));
		TestTrue(Who + TEXT(" wakes and stands"),
		         Stage.Bodies->GetUp(Person) && Arrive(Stage, *Person, Watch, EMove::Idle));
		Watch.Check(*this, TEXT("T-ENG-83 in bed"), 40.0);
		Person->ResetMoves();
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentThingsTest, "MurimGame.Runtime.Residents.T_ENG_83_Things",
                                 MurimResidentFeet::Flags)
bool FMurimResidentThingsTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	for (AMurimResidentActor* Person : Stage.Cast->GetResidents())
	{
		if (!Person->CanDo(EMove::TakeOff) || !Person->CanDo(EMove::PutOn))
		{
			continue;
		}
		const int32 Id = Person->GetResident().Id;
		const FString Who = TEXT("T-ENG-83 ") + FMurimResidentsConfig::NameOf(Id);
		Stage.Stand(*Person);
		FFeetWatch Watch(*Person);
		FStage::Pose(*Person, Watch, 1.0 / 30.0);
		TestTrue(Who + TEXT(" sets things down"),
		         Stage.Bodies->TakeOff(Person) && Arrive(Stage, *Person, Watch, EMove::Idle));
		TestEqual(Who + TEXT(" the surfaces draw the body without them"),
		          Slot(*Person, MurimResidentMaterial::AsideSlot), float(Id));
		TArray<FVector> Places;
		for (const EMurimResidentThing Thing : Person->GetMoveFacts().Find(EMove::TakeOff)->Carry)
		{
			TestTrue(Who + TEXT(" everything the clip sets down has a mesh"),
			         Thing == EMurimResidentThing::None || Person->GetThing(Thing));
		}
		for (const EMurimResidentThing Thing :
		     {EMurimResidentThing::Left, EMurimResidentThing::Right, EMurimResidentThing::Load})
		{
			if (const UStaticMeshComponent* Piece = Person->GetThing(Thing))
			{
				const FBox Box = BoxOf(*Piece);
				const double Low = Box.Min.Z - Person->GetActorLocation().Z;
				const double Off = FVector::Dist2D(Box.GetCenter(), Person->GetActorLocation());
				TestTrue(FString::Printf(TEXT("%s: %s stands in sight, %.1f cm over the ground and %.0f cm away"), *Who,
				                         MurimResidentMoves::NameOf(Thing), Low, Off),
				         Piece->IsVisible() && Low < 3.0 && Low > -3.0 && Off < 150.0);
				Places.Add(Piece->GetComponentLocation());
			}
		}
		Person->SetLeavesThings(true);
		Stage.March(*Person, Watch, 150.0, 0.0, 1.0 / 30.0);
		Stage.Run(*Person, Watch, 1.0, 1.0 / 30.0);
		int32 Index = 0;
		for (const EMurimResidentThing Thing :
		     {EMurimResidentThing::Left, EMurimResidentThing::Right, EMurimResidentThing::Load})
		{
			if (const UStaticMeshComponent* Piece = Person->GetThing(Thing))
			{
				TestTrue(Who + TEXT(" it does not follow"),
				         Piece->GetComponentLocation().Equals(Places[Index++], 0.01));
				const TArray<float>& Slots = Piece->GetCustomPrimitiveData().Data;
				TestTrue(Who + TEXT(" it is drawn where it stands"),
				         Slots.IsValidIndex(MurimResidentMaterial::SlimSlot) &&
				             Slots[MurimResidentMaterial::SlimSlot] == 0.0f);
			}
		}
		Person->SetLeavesThings(false);
		TestTrue(Who + TEXT(" comes back for them"), Stage.Bodies->PutOn(Person));
		// Drawn once at every moment: on the body, or as a thing of its own.
		bool bTwice = false;
		for (double Now = 0.0; Now < 16.0 && Person->GetMoves().HasThingsOff(); Now += 1.0 / 30.0)
		{
			Stage.Run(*Person, Watch, 1.0 / 30.0, 1.0 / 30.0);
			for (const EMurimResidentThing Thing :
			     {EMurimResidentThing::Left, EMurimResidentThing::Right, EMurimResidentThing::Load})
			{
				const UStaticMeshComponent* Piece = Person->GetThing(Thing);
				bTwice |= Piece && Piece->IsVisible() && Slot(*Person, MurimResidentMaterial::AsideSlot) == 0.0f;
			}
		}
		TestFalse(Who + TEXT(" nothing is in the hand and on the ground at once"), bTwice);
		Arrive(Stage, *Person, Watch, EMove::Idle);
		TestTrue(Who + TEXT(" wears them again"),
		         Slot(*Person, MurimResidentMaterial::AsideSlot) == 0.0f && !Person->GetMoves().HasThingsOff());
		Watch.Check(*this, TEXT("T-ENG-83 with things"), 12.0);
		Person->ResetMoves();
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentMoveDataTest, "MurimGame.Runtime.Residents.T_ENG_84_MoveData",
                                 MurimResidentFeet::Flags)
bool FMurimResidentMoveDataTest::RunTest(const FString&)
{
	const auto Read = [](const FString& Text, FMurimResidentMovesConfig& Out)
	{
		const FString Path = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
		                                     FString::Printf(TEXT("Moves_%s.json"), *FGuid::NewGuid().ToString()));
		FFileHelper::SaveStringToFile(Text, *Path);
		const bool bRead = FMurimResidentMoveData::Load(Out, Path);
		IFileManager::Get().Delete(*Path, false, true);
		return bRead;
	};
	const auto Row = [](int32 Id, const FString& Moves)
	{
		return FString::Printf(TEXT("{\"id\":%d,\"seatBackCm\":44.4,\"feetCm\":[-2.4,-0.7],\"bedCm\":[-75.4,8],"
		                            "\"moves\":{%s}}"),
		                       Id, *Moves);
	};
	const TCHAR* const Walk = TEXT("\"Walk\":{\"frames\":34,\"cycleCm\":76.7,\"l\":[0,0.6],\"r\":[0.5,1.1]}");
	const auto File = [](const FString& Rows)
	{ return FString::Printf(TEXT("{\"schemaVersion\":1,\"people\":[%s]}"), *Rows); };
	AddExpectedMessage(TEXT("ResidentMoves.json"), ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains,
	                   0);
	FMurimResidentMovesConfig Out;
	TestTrue(TEXT("T-ENG-84 one good person"), Read(File(Row(1, Walk)), Out) && Out.People.Num() == 1 &&
	                                               Out.People[0].Clips.Num() == 1 && Out.People[0].Clips[0].bLoop);
	const FString Take = TEXT(
	    "\"TakeOff\":{\"frames\":58,\"aside\":[0.24,1],\"carry\":{\"ik_hand_gun\":\"Load\"}},"
	    "\"StumbleF\":{\"frames\":42,\"l\":[],\"r\":[]},\"Sleep\":{\"frames\":150,\"l\":[],\"r\":[],\"aside\":true}");
	if (TestTrue(TEXT("T-ENG-84 things, free feet and stumbles"),
	             Read(File(Row(2, Take)), Out) && Out.People.Num() == 1))
	{
		const FMurimResidentClipSpec* Off = Out.People[0].Find(EMurimResidentMove::TakeOff);
		const FMurimResidentClipSpec* Trips = Out.People[0].Find(EMurimResidentMove::StumbleF);
		const FMurimResidentClipSpec* Sleeps = Out.People[0].Find(EMurimResidentMove::Sleep);
		TestTrue(TEXT("T-ENG-84 the part of the clip with things apart"),
		         Off && !Off->bAside && Off->Aside.From01 == 0.24 && Off->Carry[2] == EMurimResidentThing::Load &&
		             Off->Plant[0].Num() == 1);
		TestTrue(TEXT("T-ENG-84 the game steps in a stumble"), Trips && Trips->Plant[0].Num() == 1);
		TestTrue(TEXT("T-ENG-84 no sole in bed"), Sleeps && Sleeps->bAside && Sleeps->Plant[0].IsEmpty());
	}
	// One broken person never costs the others their moves.
	for (const TCHAR* Broken :
	     {TEXT("\"Walk\":{\"frames\":\"34\"}"), TEXT("\"Dance\":{\"frames\":34}"),
	      TEXT("\"Eat\":{\"frames\":30,\"carry\":{\"ik_hand_l\":\"Sword\"}}"),
	      TEXT("\"Eat\":{\"frames\":30,\"l\":[0,0.5,1]}"), TEXT("\"Eat\":{\"frames\":30,\"aside\":\"yes\"}")})
	{
		const FString Rows = Row(1, Broken) + TEXT(",") + Row(2, Walk);
		TestTrue(FString::Printf(TEXT("T-ENG-84 only the broken person is left out for %s"), Broken),
		         Read(File(Rows), Out) && Out.People.Num() == 1 && Out.People[0].Id == 2);
	}
	TestFalse(TEXT("T-ENG-84 broken text"), Read(TEXT("{\"schemaVersion\":1,"), Out));
	TestFalse(TEXT("T-ENG-84 other schema"), Read(TEXT("{\"schemaVersion\":2,\"people\":[]}"), Out));
	TestFalse(TEXT("T-ENG-84 no people"), Read(TEXT("{\"schemaVersion\":1}"), Out));
	TestFalse(TEXT("T-ENG-84 no file"), FMurimResidentMoveData::Load(Out, TEXT("Z:/nowhere/ResidentMoves.json")));
	TestTrue(TEXT("T-ENG-84 and then nobody has moves"), Out.People.IsEmpty());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentHoldTest, "MurimGame.Runtime.Residents.T_ENG_85_PauseHolds",
                                 MurimResidentFeet::Flags)
bool FMurimResidentHoldTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FStage Stage;
	if (!Stage.Start(*this))
	{
		return false;
	}
	AMurimResidentActor* Person = Stage.Cast->FindResident(4);
	Stage.Stand(*Person);
	FFeetWatch Watch(*Person);
	TestTrue(TEXT("T-ENG-85 turn"), Stage.Bodies->FaceYaw(Person, Person->GetActorRotation().Yaw + 170.0));
	Stage.Run(*Person, Watch, 0.4, 1.0 / 60.0);
	USkeletalMeshComponent& Mesh = *Person->GetMesh();
	Mesh.VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Mesh.bEnableUpdateRateOptimizations = false;
	Person->SetHeld(true);
	const FTransform Body = Person->GetActorTransform();
	const FVector Left = Mesh.GetBoneLocation(TEXT("foot_l"));
	const FVector Right = Mesh.GetBoneLocation(TEXT("foot_r"));
	TestFalse(TEXT("T-ENG-85 no new move behind a menu"), Stage.Bodies->Salute(Person));
	for (int32 Frame = 0; Frame < 30; ++Frame)
	{
		++GFrameCounter;
		Stage.Bodies->Step(1.0 / 60.0);
		Mesh.TickComponent(1.0f / 60.0f, LEVELTICK_All, nullptr);
	}
	TestTrue(TEXT("T-ENG-85 body and feet hold"), Person->GetActorTransform().Equals(Body, 0.0) &&
	                                                  Mesh.GetBoneLocation(TEXT("foot_l")).Equals(Left, 0.001) &&
	                                                  Mesh.GetBoneLocation(TEXT("foot_r")).Equals(Right, 0.001));
	Person->SetHeld(false);
	Stage.Run(*Person, Watch, 3.0, 1.0 / 60.0);
	Watch.Check(*this, TEXT("T-ENG-85 through a pause"));
	TestTrue(TEXT("T-ENG-85 then finishes the turn"),
	         Person->GetAnim()->IsStanding() && !Stage.Bodies->IsOnTheMove(Person));
	return !HasAnyErrors();
}

#endif
