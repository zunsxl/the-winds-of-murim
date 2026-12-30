#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimFootpaths.h"
#include <limits>

namespace MurimFootpathTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
} // namespace MurimFootpathTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathWalkTest, "Murim.Core.Residents.Footpaths.Walk.T-CORE-44",
                                 MurimFootpathTest::Flags)
bool FMurimFootpathWalkTest::RunTest(const FString&)
{
	FMurimFootpaths Paths;
	// The two-link detour looks shorter from above but climbs to a gallery.
	const bool bBuilt = Paths.Build({{0, 0, 0}, {100, 50, 0}, {200, 50, 0}, {300, 0, 0}, {150, 0, 400}},
	                                {{0, 4}, {4, 3}, {1, 0, TEXT("D1-01_Door_01")}, {1, 2, {}, true}, {3, 2}},
	                                {{TEXT("shop"), 0}, {TEXT("quay"), 3}});
	if (!TestTrue(TEXT("T-CORE-44 builds both walks"), bBuilt))
	{
		return false;
	}
	TArray<int32> Route{99};
	TestTrue(TEXT("shorter on foot through a door and across a cart lane"),
	         Paths.FindPath(0, 3, Route) && Route == TArray<int32>{2, 3, 4});
	TestTrue(TEXT("same links back in reverse order"), Paths.FindPath(3, 0, Route) && Route == TArray<int32>{4, 3, 2});
	TestTrue(TEXT("door blocked, use the gallery"), Paths.FindPath(0, 3, Route, {2}) && Route == TArray<int32>{0, 1});
	TestTrue(TEXT("both walks blocked, no stale route"), !Paths.FindPath(0, 3, Route, {0, 2}) && Route.IsEmpty());
	TestTrue(TEXT("blockages apply only to that request"), Paths.FindPath(0, 3, Route) && Route.Num() == 3);
	TestTrue(TEXT("already there"), Paths.FindPath(3, 3, Route) && Route.IsEmpty());
	TestFalse(TEXT("missing origin"), Paths.FindPath(-1, 1, Route));
	TestFalse(TEXT("missing goal"), Paths.FindPath(2, 5, Route));
	TestTrue(TEXT("links at a point have stable indices"), Paths.LinksAt(3) == TArray<int32>{1, 4});
	TestTrue(TEXT("missing point has no links"), Paths.LinksAt(5).IsEmpty());
	TestEqual(TEXT("walk the same door both ways"), Paths.GetLinks()[2].Other(0), 1);
	TestEqual(TEXT("unrelated door"), Paths.GetLinks()[2].Other(3), INDEX_NONE);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathOrderTest, "Murim.Core.Residents.Footpaths.Order.T-CORE-44",
                                 MurimFootpathTest::Flags)
bool FMurimFootpathOrderTest::RunTest(const FString&)
{
	FMurimFootpaths Paths;
	const bool bBuilt = Paths.Build({{0, 0, 0}, {100, 100, 0}, {-100, 100, 0}, {0, 200, 0}, {0, 100, 101}},
	                                {{0, 2}, {2, 3}, {0, 1}, {1, 3}, {3, 4}}, {{TEXT("door"), 3}, {TEXT("shop"), 3}});
	if (!TestTrue(TEXT("T-CORE-44 two places can share an entrance"), bBuilt))
	{
		return false;
	}
	TArray<int32> Found;
	for (int32 I = 0; I < 5; ++I)
	{
		TestTrue(TEXT("equal estimates visit the lower point index first despite link order"),
		         Paths.FindPath(0, 3, Found) && Found == TArray<int32>{2, 3});
	}
	Paths.Nearby({0, 100, 0}, 100, Found);
	TestTrue(TEXT("inclusive radius, equal distances by index, exclude the next floor"),
	         Found == TArray<int32>{0, 1, 2, 3});
	Paths.Nearby({-10, 100, 0}, 120, Found);
	TestTrue(TEXT("nearest first in three dimensions"), Found == TArray<int32>{2, 0, 3, 4, 1});
	Paths.Nearby({0, 0, 0}, 0, Found);
	TestTrue(TEXT("exact position"), Found == TArray<int32>{0});
	Paths.Nearby({0, 0, 0}, -1, Found);
	TestTrue(TEXT("negative radius clears results"), Found.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathInvalidTest, "Murim.Core.Residents.Footpaths.Invalid.T-CORE-44",
                                 MurimFootpathTest::Flags)
bool FMurimFootpathInvalidTest::RunTest(const FString&)
{
	FMurimFootpaths Paths;
	const TArray<FVector> Points{{0, 0, 0}, {100, 0, 0}, {200, 0, 0}};
	const TArray<FMurimFootpathLink> Links{{0, 1}, {1, 2}};
	const TMap<FString, int32> Places{{TEXT("A"), 0}};
	TestTrue(TEXT("T-CORE-44 valid setup"), Paths.Build(Points, Links, Places));
	TestFalse(TEXT("disconnected despite enough links"),
	          Paths.Build({{0, 0, 0}, {0, 0, 10}, {0, 10, 0}, {10, 0, 0}}, {{0, 1}, {1, 2}, {2, 0}}, Places));
	TestTrue(TEXT("failed rebuild leaves no old graph"),
	         Paths.GetPoints().IsEmpty() && Paths.GetLinks().IsEmpty() && Paths.GetPlaces().IsEmpty());
	TestFalse(TEXT("self link"), Paths.Build(Points, {{0, 1}, {1, 1}, {1, 2}}, Places));
	TestFalse(TEXT("duplicate reverse link"), Paths.Build(Points, {{0, 1}, {1, 2}, {1, 0}}, Places));
	TestFalse(TEXT("missing endpoint"), Paths.Build(Points, {{0, -1}, {1, 2}}, Places));
	TestFalse(TEXT("door and crossing on one link"), Paths.Build(Points, {{0, 1, TEXT("door"), true}, {1, 2}}, Places));
	TestFalse(TEXT("duplicate position"), Paths.Build({Points[0], Points[1], Points[0]}, Links, Places));
	TestFalse(TEXT("outside landscape"), Paths.Build({Points[0], Points[1], {1e30, 0, 0}}, Links, Places));
	TArray<FVector> NonFinite = Points;
	NonFinite[0].Z = std::numeric_limits<double>::quiet_NaN();
	TestFalse(TEXT("nonfinite coordinate"), Paths.Build(NonFinite, Links, Places));
	TestFalse(TEXT("invalid destination"), Paths.Build(Points, Links, {{TEXT("A"), 3}}));
	TestFalse(TEXT("empty place ID"), Paths.Build(Points, Links, {{TEXT(""), 0}}));
	TestFalse(TEXT("control character in ID"), Paths.Build(Points, Links, {{TEXT("A\nB"), 0}}));
	TestFalse(TEXT("long place ID"), Paths.Build(Points, Links, {{FString::ChrN(81, TEXT('a')), 0}}));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathCartTest, "Murim.Core.Residents.Footpaths.Cart.T-CORE-44",
                                 MurimFootpathTest::Flags)
bool FMurimFootpathCartTest::RunTest(const FString&)
{
	FMurimFootpaths Paths;
	const TArray<FVector> Way{{-1000, 0, 500}, {1000, 0, 500}};
	const TArray<FVector> Ends{{0, -170, 500}, {0, 170, 500}};
	const TMap<FString, int32> Places{{TEXT("verge"), 0}};
	TestFalse(TEXT("T-CORE-44 no unmarked crossing"), Paths.Build(Ends, {{0, 1}}, Places, Way));
	if (!TestTrue(TEXT("Marked crossing"), Paths.Build(Ends, {{0, 1, {}, true}}, Places, Way)))
	{
		return false;
	}
	TestFalse(TEXT("Cannot stop between the wheels"), Paths.AllowsWalk({0, 0, 500}, {0, 0, 500}));
	TestFalse(TEXT("Keep full body clear"), Paths.AllowsWalk({0, 129, 500}, {30, 129, 500}));
	TestTrue(TEXT("Walk on the verge"), Paths.AllowsWalk({0, 130, 500}, {30, 130, 500}));
	TestTrue(TEXT("Separate passage below"), Paths.AllowsWalk({0, 0, 100}, {40, 0, 100}));
	TestFalse(TEXT("Ordinary joins must stay outside"), Paths.AllowsWalk(Ends[1], Ends[0]));
	TestTrue(TEXT("Return crossing"), Paths.AllowsWalk(Ends[1], Ends[0], true));
	TestFalse(TEXT("Cannot use the lane lengthwise"), Paths.AllowsWalk(Ends[0], {850, 170, 500}, true));
	TestFalse(TEXT("Cannot stop halfway across"), Paths.AllowsWalk(Ends[0], {0, 30, 500}, true));
	TestFalse(TEXT("Cannot mark a verge as a crossing"), Paths.AllowsWalk(Ends[0], {0, -350, 500}, true));
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFootpathDressingTest, "Murim.Core.Residents.Footpaths.Dressing.T-CORE-44",
                                 MurimFootpathTest::Flags)
bool FMurimFootpathDressingTest::RunTest(const FString&)
{
	FMurimFootpaths Paths;
	const TArray<FVector> Ends{{0, 0, 0}, {200, 0, 0}};
	const TMap<FString, int32> Places{{TEXT("shop"), 0}};
	const FMurimFootpathObstacle Sail{{100, 120, 0}, {100, 32, 80}, 45};
	if (!TestTrue(TEXT("T-CORE-44 rotated hanging sail"), Paths.Build(Ends, {{0, 1}}, Places, {}, {Sail})))
	{
		return false;
	}
	TestFalse(TEXT("No stop in cloth"), Paths.AllowsWalk({160, 180, 0}, {160, 180, 0}));
	TestFalse(TEXT("Through cloth between clear ends"), Paths.AllowsWalk({-5, 120, 0}, {205, 120, 0}));
	TestTrue(TEXT("Separate floor below"), Paths.AllowsWalk({-5, 120, -300}, {205, 120, -300}));
	TestTrue(TEXT("Beside cloth inside its axis-aligned bounds"), Paths.AllowsWalk({100, 50, 0}, {165, 50, 0}));
	TestFalse(TEXT("No authored link through a prop"),
	          Paths.Build({{0, 120, 0}, {200, 120, 0}}, {{0, 1}}, Places, {}, {Sail}));
	return !HasAnyErrors();
}

#endif
