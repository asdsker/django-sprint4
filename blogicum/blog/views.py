
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, UserProfileForm
from .models import Category, Comment, Post

User = get_user_model()


def get_posts(only_published=True):
    posts = Post.objects.select_related(
        'author', 'category', 'location'
    )

    if only_published:
        posts = posts.filter(
            is_published=True,
            category__is_published=True,
            pub_date__lte=timezone.now(),
        )

    return posts.annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')


def paginate_posts(request, posts):
    paginator = Paginator(posts, 10)
    return paginator.get_page(request.GET.get('page'))


def get_visible_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.user == post.author:
        return post

    return get_object_or_404(get_posts(), pk=post_id)


def index(request):
    page_obj = paginate_posts(request, get_posts())
    return render(
        request,
        'blog/index.html',
        {'page_obj': page_obj},
    )


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    posts = get_posts().filter(category=category)

    context = {
        'category': category,
        'page_obj': paginate_posts(request, posts),
    }
    return render(request, 'blog/category.html', context)


def post_detail(request, post_id):
    post = get_visible_post(request, post_id)

    context = {
        'post': post,
        'form': CommentForm(),
        'comments': post.comments.select_related(
            'author'
        ).order_by('created_at'),
    }
    return render(request, 'blog/detail.html', context)


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)

    posts = get_posts(
        only_published=request.user != profile_user
    ).filter(author=profile_user)

    context = {
        'profile': profile_user,
        'page_obj': paginate_posts(request, posts),
    }
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    form = UserProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )

    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)

    return render(request, 'blog/user.html', {'form': form})


@login_required
def create_post(request):
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES if request.method == 'POST' else None,
    )

    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect(
            'blog:profile',
            username=request.user.username,
        )

    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)

    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)

    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES if request.method == 'POST' else None,
        instance=post,
    )

    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)

    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(
        Post,
        pk=post_id,
        author=request.user,
    )

    if request.method == 'POST':
        post.delete()
        return redirect('blog:index')

    context = {'form': PostForm(instance=post)}
    return render(request, 'blog/create.html', context)


@login_required
def add_comment(request, post_id):
    post = get_visible_post(request, post_id)

    if request.method == 'POST':
        form = CommentForm(request.POST)

        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
        else:
            context = {
                'post': post,
                'form': form,
                'comments': post.comments.select_related(
                    'author'
                ).order_by('created_at'),
            }
            return render(request, 'blog/detail.html', context)

    return redirect('blog:post_detail', post_id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if request.user != comment.author:
        raise PermissionDenied

    form = CommentForm(
        request.POST if request.method == 'POST' else None,
        instance=comment,
    )

    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)

    context = {
        'comment': comment,
        'form': form,
    }
    return render(request, 'blog/comment.html', context)


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post_id=post_id,
    )

    if request.user != comment.author:
        raise PermissionDenied

    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)

    context = {'comment': comment}
    return render(request, 'blog/comment.html', context)
